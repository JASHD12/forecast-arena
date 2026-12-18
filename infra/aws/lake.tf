# Ledger data lake (T492): the public ledger tables as Parquet in one bucket, a Glue catalog over
# them and an Athena workgroup with a hard bytes-scanned limit. The saved queries are the files in
# analytics/athena/, which a test proves give the same rows as the site's DuckDB queries. Public
# ledger content only; no visitor data. Nothing is created unless `enable_lake` is true.

locals {
  lake = var.enable_lake ? 1 : 0

  # Column names and Athena types of arena.analytics.sql.TABLES (a test keeps them equal).
  lake_tables = {
    questions = {
      question_id = "string"
      domain      = "string"
      template    = "string"
      entity      = "string"
      batch_date  = "date"
      target_date = "date"
      threshold   = "double"
      text        = "string"
    }
    forecasts = {
      question_id        = "string"
      forecaster_id      = "string"
      forecaster_version = "string"
      probability        = "double"
      created_at         = "timestamp"
    }
    resolutions = {
      question_id    = "string"
      outcome        = "int"
      observed_value = "double"
    }
    skips = {
      question_id   = "string"
      forecaster_id = "string"
      reason_code   = "string"
    }
  }
}

resource "aws_s3_bucket" "lake" {
  count  = local.lake
  bucket = "${var.name_prefix}-lake-${data.aws_caller_identity.current.account_id}"
}

resource "aws_s3_bucket_public_access_block" "lake" {
  count                   = local.lake
  bucket                  = aws_s3_bucket.lake[0].id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

# Query results are scratch: they expire after a week. The Parquet tables are not touched.
resource "aws_s3_bucket_lifecycle_configuration" "lake" {
  count  = local.lake
  bucket = aws_s3_bucket.lake[0].id

  rule {
    id     = "expire-results"
    status = "Enabled"

    filter {
      prefix = "results/"
    }

    expiration {
      days = 7
    }
  }
}

resource "aws_glue_catalog_database" "lake" {
  count = local.lake
  name  = replace("${var.name_prefix}_ledger", "-", "_")
}

resource "aws_glue_catalog_table" "lake" {
  for_each      = local.lake == 1 ? local.lake_tables : {}
  name          = each.key
  database_name = aws_glue_catalog_database.lake[0].name
  table_type    = "EXTERNAL_TABLE"

  parameters = {
    classification = "parquet"
  }

  storage_descriptor {
    location      = "s3://${aws_s3_bucket.lake[0].bucket}/lake/${each.key}/"
    input_format  = "org.apache.hadoop.hive.ql.io.parquet.MapredParquetInputFormat"
    output_format = "org.apache.hadoop.hive.ql.io.parquet.MapredParquetOutputFormat"

    ser_de_info {
      serialization_library = "org.apache.hadoop.hive.ql.io.parquet.serde.ParquetHiveSerDe"
    }

    dynamic "columns" {
      for_each = each.value

      content {
        name = columns.key
        type = columns.value
      }
    }
  }
}

resource "aws_athena_workgroup" "lake" {
  count = local.lake
  name  = "${var.name_prefix}-lake"

  configuration {
    enforce_workgroup_configuration = true
    bytes_scanned_cutoff_per_query  = 10485760

    result_configuration {
      output_location = "s3://${aws_s3_bucket.lake[0].bucket}/results/"
    }
  }
}

resource "aws_athena_named_query" "lake" {
  for_each  = local.lake == 1 ? toset(fileset("${path.module}/../../analytics/athena", "*.sql")) : toset([])
  name      = trimsuffix(each.value, ".sql")
  workgroup = aws_athena_workgroup.lake[0].id
  database  = aws_glue_catalog_database.lake[0].name
  query     = file("${path.module}/../../analytics/athena/${each.value}")
}
