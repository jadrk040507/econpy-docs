"""Runnable examples from the survey and longitudinal survey guides."""

import pandas as pd
from mxmicrodata import harmonize

raw_quarters = {
    "2025Q2": pd.DataFrame({"ent": ["01", "02"], "mes_cal": ["06", "06"]}),
    "2025Q3": pd.DataFrame({"cve_ent": ["01", "02"], "mes_cal": ["07", "07"]}),
}
fields = ["state_code", "cal_month"]

# Request the same output names even though the source state field changed.
tables = []
for quarter, raw in raw_quarters.items():
    table = harmonize(
        raw, survey="enoe", release=quarter, name="sdem", variables=fields,
    )
    tables.append(table)

# Append the rows. The release column tells you where each row came from.
stack = pd.concat(tables, ignore_index=True)
print(stack[["release", "state_code", "cal_month"]].to_string(index=False))


import pandas as pd

# The dwelling fields together identify one selected dwelling.
dwelling_key = ["cve_ent", "con", "v_sel", "tipo", "mes_cal"]
dwelling = pd.DataFrame(
    [["01", "00110", "01", "1", "06", "0000100"]],
    columns=[*dwelling_key, "upm"],
)
roster = dwelling[dwelling_key].loc[[0, 0, 0]].assign(
    n_hog="1", h_mud="0", n_ren=["01", "02", "03"],
)

# Keep every person. Reject duplicate dwelling keys that would add rows.
joined = roster.merge(
    dwelling, on=dwelling_key, how="left",
    validate="many_to_one", indicator=True,
)
assert len(joined) == len(roster) and joined["_merge"].eq("both").all()
print(joined[["n_ren", "upm"]].to_string(index=False))


import pandas as pd
from mxmicrodata import enoe

# Set up three roster lines in one household at its second visit.
earlier, later = "2025Q2", "2025Q3"
before = pd.DataFrame({
    "ent": "01", "cd_a": "01", "tipo": "1", "con": "00110",
    "v_sel": "01", "n_hog": "1", "h_mud": "0", "n_ent": "2",
    "r_def": "00", "c_res": "1",
    "n_ren": ["01", "02", "03"], "sex": ["2", "1", "2"],
    "eda": ["43", "29", "54"], "clase2": ["1", "2", "1"],
})
after = before.rename(columns={"ent": "cve_ent"}).assign(
    n_ent="3", sex=["2", "2", "2"], eda=["43", "29", "55"],
    clase2=["2", "1", "1"],
)
raw_frames = {earlier: before, later: after}
labor = enoe.link_panel(raw_frames, variables=["employment_status"])

# Only pair rows with an accepted link and a known employment status.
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
    rownames=["Before / after"],
)
print(transitions.rename_axis(columns=None).reset_index().to_string(index=False))


# Add a fourth visit and build the links with all three quarters.
q4 = after.assign(n_ent="4", clase2=["1", "1", "1"])
full = enoe.link_panel(
    {**raw_frames, "2025Q4": q4}, variables=["employment_status"],
)

# Get the segment ID from the first roster line in the starting quarter.
first = full["release"].eq(earlier) & full["person_line"].eq("01")
segment = full.loc[first, "panel_id"].iloc[0]
columns = ["release", "employment_status", "link_status"]
chain = full.loc[full["panel_id"].eq(segment), columns].sort_values("release")
print(f"panel_id: {segment}")
print(chain.to_string(index=False))


import pandas as pd
from mxmicrodata import enasem

# One invented master-file record maps the household and person numbers to an ID.
master = pd.DataFrame({
    "CUNICAH": ["1"], "NP": ["3"], "UNHHIDNP": ["00012003"],
    "TIPENT_21": ["1"], "TIPENT_24": ["1"], "FALLECIDO_21": ["0"],
    "FALLECIDO_24": ["0"], "AGE_21": ["61"], "AGE_24": ["64"],
    "FACTORI_21": ["120"], "FACTORI_24": ["125"],
})

# Raw interview columns end in 21 or 24. Resolve both with the same master file.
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
status = enasem.harmonize_tracking(master, years=[2021, 2024])

# Drop missing IDs so pandas cannot match two blanks. Require unique keys.
keys = ["person_id", "year"]
tracking = status.dropna(subset=keys)[["person_id", "year", "death_status_code"]]
history = interviews.dropna(subset=keys).merge(
    tracking, on=keys, how="left", validate="one_to_one", indicator="status_match",
)

# Filter by the same person ID and check both interviews found tracking rows.
person = history.loc[history["person_id"].eq("00012003")].sort_values("year")
assert person["status_match"].eq("both").all()
columns = ["person_id", "year", "age_years", "reported_diabetes", "status_match"]
print(person[columns].to_string(index=False))


from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd
from mxmicrodata import ennvih

# Make one roster per wave. The second wave shows departure and arrival.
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

# Write temporary Stata files so the example uses the Book C reader.
with TemporaryDirectory() as tmp:
    paths = {}
    for wave, raw in zip(ennvih.ROUNDS, (wave1, wave2, wave3), strict=True):
        path = Path(tmp) / f"{wave}.dta"
        raw.to_stata(path, write_index=False)
        paths[wave] = path
    family = ennvih.panel(paths)

# Filter by person ID because a household can change between waves.
person = family.loc[family["person_id"].eq("123450AP0003")]
assert not person.duplicated(["person_id", "release"]).any()
columns = ["release", "person_id", "household_id", "age_years"]
print(person[columns].to_string(index=False))


import json
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd

with TemporaryDirectory() as tmp:
    target = Path(tmp) / "enasem-history.csv"
    history.to_csv(target, index=False)

    # CSV does not store DataFrame metadata. Keep it in a separate file.
    target.with_suffix(".metadata.json").write_text(
        json.dumps({"survey": "enasem", "waves": [2021, 2024], "synthetic": True}),
        encoding="utf-8",
    )

    # Keep IDs and status codes as text to preserve leading zeros.
    restored = pd.read_csv(
        target, dtype={"person_id": "string", "death_status_code": "string"},
    )
    print(restored[["person_id", "year"]].to_string(index=False))
