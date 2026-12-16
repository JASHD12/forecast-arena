"""The site's pages, one module per family (T576).

`build_site` (in `arena.site.build`) loads one `SiteContext`, asks every family in
`FAMILIES` for its pages, renders them and lets each family write its extra files.
"""
