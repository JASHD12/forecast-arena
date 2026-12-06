"""Decision layer: turn a price forecast into a plan for a flexible load and price the plan.

Evaluation only (see `lab/prereg/decision-value-r1.md`). Nothing here writes to the ledger or
changes a live forecaster. Prices are day-ahead spot prices in EUR per MWh, one value per hour of
a Berlin day; costs are the spot energy component only (no VAT, grid fees or taxes).
"""
