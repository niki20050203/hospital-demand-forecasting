"""
Generates a SYNTHETIC hospital-records dataset that mimics the problem statement:
4 hospitals (Pune community-clinic network), ~500,000 rows, diagnosis as free text,
age sometimes entered as date of birth, missing discharge dates, system outage,
duplicate upload, a one-day screening-camp spike, Diwali/Holi effects, dengue-season surge.

NOTE: This is NOT real patient data. Everything is simulated (fixed random seed).
Run:  python generate_data.py
"""
import numpy as np
import pandas as pd
from pathlib import Path

SEED = 2025
rng = np.random.default_rng(SEED)

START, END = pd.Timestamp("2022-11-28"), pd.Timestamp("2026-11-29")   # 208 full weeks (Mon-Sun)
days = pd.date_range(START, END, freq="D")
D = len(days)

HOSP = {"Pune Central Clinic": 1.30, "Hadapsar Community Clinic": 1.00,
        "Pimpri Community Clinic": 1.10, "Kothrud Community Clinic": 0.80}
GROUPS = ["Respiratory", "Fever_Dengue", "Gastro", "Chronic_Care", "Injury_Ortho", "Other"]
SHARE = np.array([0.22, 0.17, 0.14, 0.21, 0.10, 0.16])
BASE = 50.5   # average OPD visits per day for a hospital with scale 1.0

PHRASES = {
    "Respiratory": ["cough and cold", "URTI", "upper respiratory infection", "asthma exacerbation", "bronchitis",
                    "sore throat", "wheezing", "viral cold", "pneumonia", "allergic rhinitis"],
    "Fever_Dengue": ["dengue fever", "dengue NS1 positive", "viral fever", "fever with body ache", "malaria suspected",
                     "typhoid fever", "chikungunya", "fever with rash", "platelet low fever", "pyrexia of unknown origin"],
    "Gastro": ["gastroenteritis", "loose motions", "acute diarrhoea", "food poisoning", "vomiting and abdominal pain",
               "acidity", "gastritis", "dehydration due to diarrhoea", "hepatitis A"],
    "Chronic_Care": ["diabetes follow up", "hypertension follow up", "HTN review", "type 2 diabetes mellitus",
                     "thyroid follow up", "COPD review", "chronic kidney disease follow up",
                     "arthritis pain follow up", "cardiac follow up"],
    "Injury_Ortho": ["fracture wrist", "road traffic accident injury", "sprain ankle", "burn injury",
                     "fall with back pain", "laceration wound", "knee pain ortho", "fracture forearm", "firecracker burn"],
    "Other": ["skin rash", "eye irritation", "ENT infection", "dental pain", "antenatal checkup",
              "routine health checkup", "headache", "UTI", "anaemia", "general weakness"],
}
LAB = {"Fever_Dengue": ["NS1 antigen", "CBC", "platelet count", "malaria smear"], "Chronic_Care": ["HbA1c", "lipid profile", "creatinine", "TSH"],
       "Gastro": ["stool routine", "CBC", "LFT"], "Respiratory": ["chest X-ray", "CBC"], "Injury_Ortho": ["X-ray"], "Other": ["CBC", "urine routine", "Hb"]}
P_LAB = dict(Fever_Dengue=.65, Chronic_Care=.35, Gastro=.25, Respiratory=.15, Injury_Ortho=.15, Other=.20)
P_ADM = dict(Fever_Dengue=.16, Injury_Ortho=.15, Gastro=.08, Respiratory=.07, Chronic_Care=.05, Other=.03)
P_BILL = 0.23
AGE_MU = dict(Chronic_Care=58, Injury_Ortho=32, Respiratory=30, Fever_Dengue=28, Gastro=27, Other=38)
AGE_SD = dict(Chronic_Care=14, Injury_Ortho=16, Respiratory=22, Fever_Dengue=17, Gastro=20, Other=18)
LOS_EXTRA = dict(Fever_Dengue=1.5, Injury_Ortho=1.0, Gastro=0.0, Respiratory=0.5, Chronic_Care=0.5, Other=0.0)

HOLI = pd.to_datetime(["2023-03-08", "2024-03-25", "2025-03-14", "2026-03-04"])
DIWALI = pd.to_datetime(["2023-11-12", "2024-11-01", "2025-10-21", "2026-11-08"])   # Lakshmi Pujan
SURGE = {2022: 1.4, 2023: 2.2, 2024: 1.7, 2025: 2.0, 2026: 1.9}                                  # dengue surge size by year


def seasonal(g, doy, year):
    if g == "Respiratory":  return 1 + 0.35 * np.cos(2 * np.pi * (doy - 15) / 365)
    if g == "Fever_Dengue":
        s = np.array([SURGE[y] for y in year])
        return 0.7 + s * np.exp(-0.5 * ((doy - 258) / 30) ** 2)
    if g == "Gastro":       return 0.85 + 0.45 * np.exp(-0.5 * ((doy - 200) / 45) ** 2)
    if g == "Chronic_Care": return 1 + 0.05 * np.sin(2 * np.pi * doy / 365)
    if g == "Injury_Ortho": return 1 + 0.10 * np.cos(2 * np.pi * (doy - 120) / 365)
    return np.ones(len(doy))


dow = np.array([1.25, 1.10, 1.00, 1.00, 0.95, 0.85, 0.35])[days.dayofweek]
doy, yr = days.dayofyear.values, days.year.values
trend = 1 + 0.04 * (np.arange(D) / 365.25)

hol = np.ones((D, len(GROUPS)))
for d in HOLI:
    i = (d - START).days
    hol[i, :] *= 0.35; hol[i + 1, :] *= 0.80
for d in DIWALI:
    i = (d - START).days
    for off, f in zip([-1, 0, 1, 2, 3], [0.70, 0.30, 0.40, 0.60, 0.85]):
        hol[i + off, :] *= f
    for off in (-1, 0, 1):                                  # firecracker injuries
        hol[i + off, GROUPS.index("Injury_Ortho")] = 1.7

hosp_names, hosp_scale = list(HOSP), np.array(list(HOSP.values()))
lam = np.zeros((D, len(hosp_names), len(GROUPS)))
for gi, g in enumerate(GROUPS):
    base_day = BASE * SHARE[gi] * dow * seasonal(g, doy, yr) * trend * hol[:, gi]
    lam[:, :, gi] = base_day[:, None] * hosp_scale[None, :]
lam *= rng.gamma(40, 1 / 40, size=lam.shape)               # over-dispersion

# data-quality events
ko = hosp_names.index("Kothrud Community Clinic")
outage = (days >= "2023-06-12") & (days <= "2023-06-25")
lam[outage, ko, :] = 0                                      # system outage: 2 weeks of no records
camp_day = int((pd.Timestamp("2024-09-21") - START).days)
lam[camp_day, hosp_names.index("Pimpri Community Clinic"), GROUPS.index("Chronic_Care")] *= 4   # free screening camp

counts = rng.poisson(lam)
di, hi, gi = np.indices(counts.shape)
rep = counts.ravel()
opd = pd.DataFrame({"d": np.repeat(di.ravel(), rep), "h": np.repeat(hi.ravel(), rep), "g": np.repeat(gi.ravel(), rep)})
n = len(opd)
group = np.array(GROUPS)[opd.g.values]


def noisy(text_arr):
    s = pd.Series(text_arr)
    u = rng.random(len(s))
    s = s.where(~(u < 0.12), s.str.upper())
    s = s.where(~((u >= 0.12) & (u < 0.24)), s.str.title())
    m = (u >= 0.24) & (u < 0.32)
    s = s.where(~m, "  " + s + " .")
    m = (u >= 0.32) & (u < 0.38)                           # typo: drop one character
    idx = np.where(m)[0]
    for k in idx:
        t = s.iat[k]
        p = int(rng.integers(1, max(2, len(t) - 1)))
        s.iat[k] = t[:p] + t[p + 1:]
    return s.values


diag = np.empty(n, dtype=object)
for g in GROUPS:
    m = group == g
    diag[m] = rng.choice(PHRASES[g], m.sum())
diag = noisy(diag)

age = np.zeros(n)
for g in GROUPS:
    m = group == g
    age[m] = rng.normal(AGE_MU[g], AGE_SD[g], m.sum())
age = np.clip(np.round(age), 0, 95).astype(int)
vdate = days[opd.d.values]
age_s = age.astype(str).astype(object)
dob_mask = rng.random(n) < 0.06                              # age typed as date of birth in some rows
dob = vdate[dob_mask] - pd.to_timedelta(age[dob_mask] * 365 + rng.integers(0, 364, dob_mask.sum()), unit="D")
fmt = rng.random(dob_mask.sum()) < 0.5
age_s[dob_mask] = np.where(fmt, dob.strftime("%d-%m-%Y"), dob.strftime("%d/%m/%Y"))
bad = rng.random(n) < 0.002
age_s[bad] = rng.choice(["999", "-3", "150"], bad.sum())

pid = "P" + rng.integers(1, 150000, n).astype(str)
base_df = pd.DataFrame({
    "hospital": np.array(hosp_names)[opd.h.values], "record_type": "OPD", "visit_date": vdate.strftime("%Y-%m-%d"),
    "patient_id": pid, "diagnosis_text": diag, "age_or_dob": age_s,
    "admission_date": None, "discharge_date": None, "lab_test": None, "amount_inr": np.nan, "_g": group})

parts = [base_df]
# lab rows
pl = np.array([P_LAB[g] for g in group]); m = rng.random(n) < pl
lab = base_df[m].copy(); lab["record_type"] = "LAB"
lab["lab_test"] = [rng.choice(LAB[g]) for g in lab._g.values]
parts.append(lab)
# billing rows
m = rng.random(n) < P_BILL
bill = base_df[m].copy(); bill["record_type"] = "BILLING"
bill["amount_inr"] = np.round(rng.lognormal(6.3, 0.6, len(bill)), 0)
parts.append(bill)
# admission rows
pa = np.array([P_ADM[g] for g in group]); m = rng.random(n) < pa
adm = base_df[m].copy(); adm["record_type"] = "ADMISSION"
los = np.ceil(rng.gamma(2.0, 1.4, len(adm)) + np.array([LOS_EXTRA[g] for g in adm._g.values])).astype(int)
adm["admission_date"] = adm["visit_date"]
dis = pd.to_datetime(adm["visit_date"]) + pd.to_timedelta(los, unit="D")
adm["discharge_date"] = dis.dt.strftime("%Y-%m-%d")
adm.loc[rng.random(len(adm)) < 0.12, "discharge_date"] = None   # missing discharge dates
parts.append(adm)

df = pd.concat(parts, ignore_index=True)
df = df.sample(frac=1, random_state=SEED).reset_index(drop=True)
df.insert(0, "record_id", ["R" + str(i).zfill(7) for i in range(1, len(df) + 1)])

# duplicate batch upload: one hospital-day uploaded 8 times
dup_day = "2024-02-12"
dm = (df.hospital == "Hadapsar Community Clinic") & (df.visit_date == dup_day)
dups = pd.concat([df[dm]] * 7, ignore_index=True)
dups["record_id"] = ["D" + str(i).zfill(7) for i in range(len(dups))]
df = pd.concat([df, dups], ignore_index=True).sort_values(["visit_date", "record_id"]).reset_index(drop=True)

Path("data").mkdir(exist_ok=True)
df.drop(columns="_g").to_csv("data/hospital_records.csv", index=False)
print(f"Rows: {len(df):,} | OPD rows: {(df.record_type=='OPD').sum():,} | file: data/hospital_records.csv")
