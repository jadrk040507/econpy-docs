"""Runnable examples from the Microdata and panel exercises guide."""

import pandas as pd
from mxmicrodata import harmonize

# Create three example roster rows for the first quarter.
earlier, later = "2025Q2", "2025Q3"
before = pd.DataFrame({
    "ent": ["01", "01", "01"], "cd_a": ["01"] * 3, "tipo": ["1"] * 3,
    "con": ["00110"] * 3, "v_sel": ["01"] * 3, "n_hog": ["1"] * 3,
    "h_mud": ["0"] * 3, "n_ren": ["01", "02", "03"], "n_ent": ["2"] * 3,
    "r_def": ["00"] * 3, "c_res": ["1"] * 3, "sex": ["2", "1", "2"],
    "eda": ["43", "29", "54"], "clase2": ["1", "2", "1"],
    "mes_cal": ["06"] * 3, "fac_tri": ["120", "125", "130"],
})

# The next release renames the state field and updates the interviews.
after = before.rename(columns={"ent": "cve_ent"}).assign(
    n_ent="3", mes_cal="07", sex=["2", "2", "2"], eda=["43", "29", "55"],
    clase2=["2", "1", "1"],
)
raw_frames = {earlier: before, later: after}

# Ask for the same field names in both quarters, regardless of source names.
fields = ["state_code", "cal_month", "qtr_weight", "employment_status"]
quarters = []
for quarter, raw in raw_frames.items():
    table = harmonize(
        raw, survey="enoe", release=quarter, name="sdem", variables=fields,
    )
    quarters.append(table)

# Stack the tables. The release column keeps each row's quarter visible.
stack = pd.concat(quarters, ignore_index=True)
months = stack.groupby("release")["cal_month"].first().to_dict()
assert months == {earlier: "06", later: "07"}
columns = ["release", "state_code", "cal_month", "employment_status"]
print(stack[columns].to_string(index=False))


# Use the original dwelling key for this quarter and make one dwelling row.
dwelling_key = ["ent", "con", "v_sel", "tipo", "mes_cal"]
dwellings = before[dwelling_key].drop_duplicates().assign(upm="0000100")

# Keep every roster row. Reject a dwelling key that would duplicate people.
roster = before.merge(
    dwellings, on=dwelling_key, how="left",
    validate="many_to_one", indicator="dwelling_match",
).assign(release=earlier)

# Check that the join kept the same number of rows and matched every one.
assert len(roster) == len(before)
assert roster["dwelling_match"].eq("both").all()
print(roster[["release", "n_ren", "upm"]].to_string(index=False))


from mxmicrodata import enoe

# Build both quarters together so they share the same candidate segment IDs.
labor = enoe.link_panel(raw_frames, variables=["employment_status"])

# Keep rows with a link in the right direction and a known work status.
starts = labor["release"].eq(earlier) & labor["linked_to_next"]
ends = labor["release"].eq(later) & labor["link_status"].eq("linked_from_previous")
columns = ["panel_id", "employment_status"]
start = labor.loc[starts, columns].dropna()
end = labor.loc[ends, columns].dropna()

# Put both statuses on one row. Reject repeated IDs on either side.
paired = start.merge(
    end, on="panel_id", validate="one_to_one", suffixes=("_before", "_after"),
)
transitions = pd.crosstab(
    paired["employment_status_before"], paired["employment_status_after"],
    rownames=["Before"], colnames=["After"],
)
assert len(paired) == 2
assert transitions.loc["employed", "unemployed"] == 1
display_table = transitions.rename_axis(index="Before / after", columns=None)
print(display_table.reset_index().to_string(index=False))


# Add a fourth visit and build the links again with all three quarters.
q4 = after.assign(n_ent="4", mes_cal="10", clase2=["1", "1", "1"])
full = enoe.link_panel(
    {**raw_frames, "2025Q4": q4}, variables=["employment_status"],
)

# Find the first-quarter roster row and use its ID to see the whole chain.
first = full["release"].eq(earlier) & full["person_line"].eq("01")
segment = full.loc[first, "panel_id"].iloc[0]
columns = ["release", "employment_status", "link_status"]
chain = full.loc[full["panel_id"].eq(segment), columns].sort_values("release")
assert chain["employment_status"].tolist() == ["employed", "unemployed", "employed"]
print(f"panel_id: {segment}")
print(chain.to_string(index=False))


from mxmicrodata import enasem

# The master file maps the survey's household and person numbers to one ID.
master = pd.DataFrame({
    "CUNICAH": ["1"], "NP": ["3"], "UNHHIDNP": ["00012003"],
    "TIPENT_21": ["1"], "TIPENT_24": ["1"], "FALLECIDO_21": ["0"],
    "FALLECIDO_24": ["0"], "AGE_21": ["61"], "AGE_24": ["64"],
    "FACTORI_21": ["120"], "FACTORI_24": ["125"],
})

# Interview columns end in 21 or 24. Harmonize both with the same master file.
cores = []
for year, age, diabetes in [(2021, "61", "2"), (2024, "64", "1")]:
    suffix = str(year)[-2:]
    raw = pd.DataFrame({
        "CUNICAH": ["00001"], "NP": ["003"], f"AGE_{suffix}": [age],
        f"SEX_{suffix}": ["2"], f"TIPENT_{suffix}": ["1"],
        f"FACTORI_{suffix}": ["120"], f"FACTORH_{suffix}": ["95"],
        f"C4_{suffix}": ["2"], f"C6_{suffix}": [diabetes],
        f"I2_{suffix}": ["1"], f"C1_{suffix}": ["3"],
    })
    cores.append(enasem.harmonize(raw, year=year, tracker=master))
interviews = pd.concat(cores, ignore_index=True)

# Reshape the master file to one tracking row per person and year.
status = enasem.harmonize_tracking(master, years=[2021, 2024])

# Skip blank IDs so they cannot match. Require one row per person and year
# in each table so the join cannot duplicate interviews.
keys = ["person_id", "year"]
tracking_columns = ["person_id", "year", "death_status_code"]
history = interviews.dropna(subset=keys).merge(
    status.dropna(subset=keys)[tracking_columns],
    on=keys, how="left", validate="one_to_one", indicator="status_match",
)

# Filter to one person and check that both interviews found a tracking row.
person = history.loc[history["person_id"].eq("00012003")].sort_values("year")
assert person["age_years"].tolist() == [61, 64]
assert person["status_match"].eq("both").all()
columns = ["person_id", "year", "age_years", "reported_diabetes"]
print(person[columns].to_string(index=False))


from pathlib import Path
from tempfile import TemporaryDirectory
from mxmicrodata import ennvih

# Make one roster per wave. The middle wave shows departure and arrival.
wave1 = pd.DataFrame({
    "folio": [12345000], "ls": [3], "ls09": [1], "ls04": [3],
    "ls02_1": [1], "ls02_2": [20],
})
wave2 = pd.DataFrame({
    "folio": [12345000, 12345003], "ls": [3, 1], "pid_link": [1234500003] * 2,
    "ls01a": [3, 4], "ls04": [3, 3], "ls02_1": [1, 1], "ls02_2": [23, 23],
})
wave3 = pd.DataFrame({
    "folio": ["123450BP03"], "ls": [1], "pid_link": ["123450 AP 00 03"],
    "ls01a": [1], "ls04": [3], "ls02_1": [1], "ls02_2": [27],
})

# Write temporary Stata files so the example uses the real Book C reader.
with TemporaryDirectory() as tmp:
    paths = {}
    for wave, raw in zip(ennvih.ROUNDS, (wave1, wave2, wave3), strict=True):
        path = Path(tmp) / f"{wave}.dta"
        raw.to_stata(path, write_index=False)
        paths[wave] = path
    family = ennvih.panel(paths)
    # Keep departure rows in a separate table for checking roster changes.
    roster_audit = ennvih.panel(paths, current_only=False)

# Search by person ID, which continues across waves even if the household changes.
person = family.loc[family["person_id"].eq("123450AP0003")]
assert person["release"].tolist() == list(ennvih.ROUNDS)
assert person["person_id"].nunique() == 1
assert person["household_id"].iloc[0] != person["household_id"].iloc[1]
assert not person.duplicated(["person_id", "release"]).any()
assert roster_audit["current_member"].eq(False).sum() == 1
columns = ["release", "person_id", "household_id", "age_years"]
print(person[columns].to_string(index=False))


import json

with TemporaryDirectory() as tmp:
    # Save the ENASEM history from exercise 4.
    target = Path(tmp) / "enasem-history.csv"
    history.to_csv(target, index=False)

    # CSV does not store metadata. Keep the survey and waves in a JSON file.
    target.with_suffix(".metadata.json").write_text(
        json.dumps({"survey": "enasem", "waves": [2021, 2024], "synthetic": True}),
        encoding="utf-8",
    )

    # Read identifiers and status codes as text to preserve leading zeros.
    restored = pd.read_csv(
        target, dtype={"person_id": "string", "death_status_code": "string"},
    )
    assert restored["person_id"].tolist() == ["00012003", "00012003"]
    print(restored[["person_id", "year"]].to_string(index=False))
