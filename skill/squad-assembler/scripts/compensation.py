"""Add comparable cost bands in one currency with explicit time and cost scopes."""

from decimal import Decimal
from fractions import Fraction
from math import ceil

from contracts import InputError, validate
from practices import date_value


PERIODS = ("monthly", "annual", "mandate", "setup")
BANDS = ("low", "typical", "high")
DIRECT = {"base_pay", "variable_pay", "contract_fees", "outsourcing"}


def dec(value):
    return Decimal(str(value))


def minor_units(amount):
    return ceil(amount * 100)


def exact(value):
    return Fraction(str(value))


def _quantity(item, period, mandate_months):
    units = item.get("units", {})
    if period == "setup":
        return exact(units.get("setup", 1)) if item["timing"] == "setup" else 0
    if item["timing"] == "setup":
        return 0
    if period in units:
        return exact(units[period])
    if item["timing"] == "mandate":
        if period != "mandate":
            return 0
        return 1 if item["basis"] == "fixed" else None
    months = {"monthly": 1, "annual": 12, "mandate": mandate_months}[period]
    if months is None:
        return None
    if item["basis"] == "monthly":
        return exact(months)
    if item["basis"] == "annual":
        return exact(months) / 12
    return None


def checked_estimate(item):
    validate(item, "compensation-estimate")
    if not item["low"] <= item.get("typical", item["low"]) <= item["high"]:
        raise InputError("compensation ranges must satisfy low <= typical <= high")
    origin = item["benchmark"]
    for field in ("publication_date", "retrieved_on"):
        date_value(origin.get(field))
    if origin["kind"] in {"published_benchmark", "verified_statutory"}:
        missing = {"url", "publication_date", "retrieved_on", "geography"} - origin.keys()
        if missing:
            raise InputError("published or statutory cost requires " + ", ".join(sorted(missing)))
    if item["component"] == "employer_contributions" and origin["kind"] == "published_benchmark":
        raise InputError("aggregate benchmark must be labeled as a planning assumption for employer contributions")
    if item["timing"] == "setup" and item["basis"] != "fixed" and "setup" not in item.get("units", {}):
        raise InputError("non-fixed setup rates need explicit setup units")


def price(group, headcount, currency, mandate_months, complete):
    """Return line-item estimates and period ranges in hundredths of the specified currency."""
    totals = {period: dict.fromkeys(BANDS, 0) | {"complete": complete} for period in PERIODS}
    direct = {period: dict.fromkeys(BANDS, 0) | {"complete": complete} for period in PERIODS}
    breakdown = []
    for item in group:
        count = headcount if item["scope"] == "per_person" else 1
        line = {"estimate": item, "cost": {}}
        for period in PERIODS:
            quantity = _quantity(item, period, mandate_months)
            bucket = totals[period]
            buckets = [bucket, direct[period]] if item["component"] in DIRECT else [bucket]
            if count == 0 or quantity == 0:
                amounts = dict.fromkeys(BANDS, 0)
            elif item["currency"] != currency or quantity is None:
                amounts = dict.fromkeys(BANDS, None)
                for target in buckets:
                    target["complete"] = False
            else:
                amounts = {band: minor_units(exact(item[band]) * quantity * count) if band in item else None
                           for band in BANDS}
            line["cost"][period] = amounts
            for target in buckets:
                for band in BANDS:
                    if band == "typical" and amounts[band] is None:
                        target[band] = None
                    elif amounts[band] is not None and target[band] is not None:
                        target[band] += amounts[band]
        breakdown.append(line)
    return totals, direct, breakdown


def combine(groups):
    result = {}
    for period in PERIODS:
        values = [group[period] for group in groups]
        bands = {band: None if any(value[band] is None for value in values) else sum(value[band] for value in values)
                 for band in BANDS}
        result[period] = bands | {"complete": all(value["complete"] for value in values)}
    return result


def display(group):
    return {period: {band: value / 100 if band != "complete" and value is not None else value
                     for band, value in bands.items()} for period, bands in group.items()}
