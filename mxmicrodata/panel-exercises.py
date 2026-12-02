"""Runnable examples from the Microdata and panel exercises guide."""

import pandas as pd
from mxmicrodata import harmonize

earlier, later = "2025Q2", "2025Q3"
before = pd.DataFrame({
    "ent": ["01", "01", "01"], "cd_a": ["01"] * 3, "tipo": ["1"] * 3,
    "con": ["00110"] * 3, "v_sel": ["01"] * 3, "n_hog": ["1"] * 3,
    "h_mud": ["0"] * 3, "n_ren": ["01", "02", "03"], "n_ent": ["2"] * 3,
    "r_def": ["00"] * 3, "c_res": ["1"] * 3, "sex": ["2", "1", "2"],
    "eda": ["43", "29", "54"], "clase2": ["1", "2", "1"],
    "mes_cal": ["06"] * 3, "fac_tri": ["120", "125", "130"],
})
after = before.rename(columns={"ent": "cve_ent"}).assign(
    n_ent="3", mes_cal="07", sex=["2", "2", "2"], eda=["43", "29", "55"],
    clase2=["2", "1", "1"],
)
raw_frames = {earlier: before, later: after}
fields = ["state_code", "cal_month", "qtr_weight", "employment_status"]
stack = pd.concat(
    [harmonize(raw, survey="enoe", release=quarter, name="sdem", variables=fields)
     for quarter, raw in raw_frames.items()],
    ignore_index=True,
)
assert stack.groupby("release")["cal_month"].first().to_dict() == {earlier: "06", later: "07"}
print(stack[["release", "state_code", "cal_month", "employment_status"]])


dwelling_key = ["ent", "con", "v_sel", "tipo", "mes_cal"]
dwellings = before[dwelling_key].drop_duplicates().assign(upm="0000100")
roster = before.merge(
    dwellings, on=dwelling_key, how="left", validate="many_to_one", indicator="dwelling_match",
).assign(release=earlier)
assert len(roster) == len(before) and roster["dwelling_match"].eq("both").all()
print(roster[["release", "n_ren", "upm"]])


from mxmicrodata import enoe

labor = enoe.link_panel(raw_frames, variables=["employment_status"])
start = labor.loc[labor["release"].eq(earlier) & labor["linked_to_next"],
                  ["panel_id", "employment_status"]].dropna()
end = labor.loc[labor["release"].eq(later) & labor["link_status"].eq("linked_from_previous"),
                ["panel_id", "employment_status"]].dropna()
paired = start.merge(end, on="panel_id", validate="one_to_one", suffixes=("_before", "_after"))
transitions = pd.crosstab(paired["employment_status_before"], paired["employment_status_after"])
assert len(paired) == 2 and transitions.loc["employed", "unemployed"] == 1
print(transitions)

segment = paired.loc[paired["employment_status_after"].eq("unemployed"), "panel_id"].iloc[0]
print(labor.loc[labor["panel_id"].eq(segment), ["release", "age_years", "employment_status"]])


q4 = after.assign(n_ent="4", mes_cal="10", clase2=["1", "1", "1"])
full = enoe.link_panel({**raw_frames, "2025Q4": q4}, variables=["employment_status"])
first = full["release"].eq(earlier) & full["person_line"].eq("01")
segment = full.loc[first, "panel_id"].iloc[0]
chain = full.loc[full["panel_id"].eq(segment), ["release", "employment_status", "link_status"]]
assert chain["employment_status"].tolist() == ["employed", "unemployed", "employed"]
print(chain)


from mxmicrodata import enasem

master = pd.DataFrame({
    "CUNICAH": ["1"], "NP": ["3"], "UNHHIDNP": ["00012003"],
    "TIPENT_21": ["1"], "TIPENT_24": ["1"], "FALLECIDO_21": ["0"],
    "FALLECIDO_24": ["0"], "AGE_21": ["61"], "AGE_24": ["64"],
    "FACTORI_21": ["120"], "FACTORI_24": ["125"],
})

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
keys = ["person_id", "year"]
history = interviews.dropna(subset=keys).merge(
    status.dropna(subset=keys)[[*keys, "death_status_code"]],
    on=keys, how="left", validate="one_to_one", indicator="status_match",
)
person = history.loc[history["person_id"].eq("00012003")].sort_values("year")
assert person["age_years"].tolist() == [61, 64]
assert person["status_match"].eq("both").all()
print(person[["person_id", "year", "age_years", "reported_diabetes", "death_status_code"]])


from pathlib import Path
from tempfile import TemporaryDirectory
from mxmicrodata import ennvih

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
with TemporaryDirectory() as tmp:
    paths = {}
    for wave, raw in zip(ennvih.ROUNDS, (wave1, wave2, wave3), strict=True):
        path = Path(tmp) / f"{wave}.dta"
        raw.to_stata(path, write_index=False)
        paths[wave] = path
    family = ennvih.panel(paths)
    roster_audit = ennvih.panel(paths, current_only=False)

person = family.loc[family["person_id"].eq("123450AP0003")]
assert person["release"].tolist() == list(ennvih.ROUNDS)
assert person["person_id"].nunique() == 1
assert person["household_id"].iloc[0] != person["household_id"].iloc[1]
assert not person.duplicated(["person_id", "release"]).any()
assert roster_audit["current_member"].eq(False).sum() == 1
print(person[["release", "person_id", "household_id", "age_years"]])


import json

with TemporaryDirectory() as tmp:
    target = Path(tmp) / "enasem-history.csv"
    history.to_csv(target, index=False)
    target.with_suffix(".metadata.json").write_text(
        json.dumps({"survey": "enasem", "waves": [2021, 2024], "synthetic": True}),
        encoding="utf-8",
    )
    restored = pd.read_csv(target, dtype={"person_id": "string", "death_status_code": "string"})
    assert restored["person_id"].tolist() == ["00012003", "00012003"]
