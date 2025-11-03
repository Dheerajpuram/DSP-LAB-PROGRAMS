import streamlit as st
import pandas as pd
import numpy as np
import io

# ------------------------------
# Utility Functions
# ------------------------------

def generalize_zip(zipcode, level):
    if pd.isna(zipcode): return zipcode
    s = str(zipcode)
    if level <= 0: return s
    if level >= len(s): return "*" * len(s)
    return s[:len(s) - level] + "*" * level

def generalize_age(age, bin_size):
    if pd.isna(age): return age
    try:
        age = int(age)
    except ValueError:
        return age
    start = (age // bin_size) * bin_size
    return f"{start}-{start+bin_size-1}"

def equivalence_classes(df, quasi_identifiers):
    if not quasi_identifiers:
        grouped = pd.DataFrame(columns=quasi_identifiers + ["count"])
        merged = df.copy()
        merged["count"] = len(df)
        return merged, grouped
    grouped = df.groupby(quasi_identifiers).size().reset_index(name="count")
    merged = df.merge(grouped, on=quasi_identifiers, how="left")
    return merged, grouped

def reidentification_risk(df, quasi_identifiers):
    if not quasi_identifiers:
        n = len(df)
        if n == 0:
            return {"min_eq_size": 0, "avg_eq_size": 0, "naive_min_risk": 1.0, "unique_fraction": 0.0}
        return {"min_eq_size": n, "avg_eq_size": float(n), "naive_min_risk": 1.0 / n, "unique_fraction": 0.0}

    _, grouped = equivalence_classes(df, quasi_identifiers)
    if grouped.empty and len(df) > 0:
        n = len(df)
        return {"min_eq_size": n, "avg_eq_size": float(n), "naive_min_risk": 1.0 / n, "unique_fraction": 0.0}
    elif grouped.empty and len(df) == 0:
        return {"min_eq_size": 0, "avg_eq_size": 0, "naive_min_risk": 1.0, "unique_fraction": 0.0}

    min_size = int(grouped["count"].min())
    avg_size = float(grouped["count"].mean())
    naive_min_risk = 1.0 / min_size if min_size > 0 else 1.0
    unique_frac = (grouped["count"] == 1).sum() / len(df)
    return {"min_eq_size": min_size, "avg_eq_size": avg_size, "naive_min_risk": naive_min_risk, "unique_fraction": unique_frac}

def apply_k_anonymity(df, quasi_identifiers, k):
    df_work = df.copy()

    def make_qis(d, zip_level, age_bin):
        d = d.copy()
        qi_cols_used = []
        if "Zip" in quasi_identifiers and "Zip" in d.columns:
            d["Zip_g"] = d["Zip"].apply(lambda z: generalize_zip(z, zip_level))
            qi_cols_used.append("Zip_g")
        elif "Zip" in d.columns:
            qi_cols_used.append("Zip")

        if "Age" in quasi_identifiers and "Age" in d.columns:
            d["Age_g"] = d["Age"].apply(lambda a: generalize_age(a, age_bin))
            qi_cols_used.append("Age_g")
        elif "Age" in d.columns:
            qi_cols_used.append("Age")

        for q in quasi_identifiers:
            if q not in ["Zip", "Age"] and q in d.columns:
                qi_cols_used.append(q)
        return d, list(set(qi_cols_used))

    zip_level = 0
    age_bin = 5
    zipped, risk_qis = make_qis(df_work, zip_level, age_bin)

    if not risk_qis:
        stats = reidentification_risk(df_work, [])
        return df_work, stats, []

    stats = reidentification_risk(zipped, risk_qis)
    max_zip_level = 5
    max_age_bin = 80

    while stats["min_eq_size"] < k:
        if "Zip" in quasi_identifiers and zip_level < max_zip_level:
            zip_level += 1
        elif "Age" in quasi_identifiers and age_bin < max_age_bin:
            age_bin = min(age_bin * 2, max_age_bin)
        else:
            break
        zipped, risk_qis = make_qis(df_work, zip_level, age_bin)
        stats = reidentification_risk(zipped, risk_qis)
    return zipped, stats, risk_qis

def l_diversity_check(df, quasi_identifiers, sensitive_attr, l):
    if sensitive_attr not in df.columns:
        return {"total_classes": 0, "failing_classes": 0, "failing_fraction": 0.0}
    if not quasi_identifiers:
        distinct_sens = df[sensitive_attr].nunique()
        failing = 1 if distinct_sens < l else 0
        return {"total_classes": 1, "failing_classes": failing, "failing_fraction": float(failing)}

    merged = df.groupby(quasi_identifiers)[sensitive_attr].nunique().reset_index(name="distinct_sens")
    failing = merged[merged["distinct_sens"] < l]
    return {"total_classes": len(merged), "failing_classes": len(failing), "failing_fraction": (len(failing) / len(merged)) if len(merged) > 0 else 0}

def t_closeness_check(df, quasi_identifiers, sensitive_attr, t):
    if sensitive_attr not in df.columns:
        return {"num_classes": 0, "failing_classes": 0, "failing_fraction": 0.0}
    if not quasi_identifiers:
        return {"num_classes": 1, "failing_classes": 0, "failing_fraction": 0.0}

    global_dist = df[sensitive_attr].value_counts(normalize=True)
    grouped = df.groupby(quasi_identifiers)
    failing, num_classes = 0, 0

    for _, group in grouped:
        num_classes += 1
        class_dist = group[sensitive_attr].value_counts(normalize=True)
        all_idx = global_dist.index.union(class_dist.index)
        gd = global_dist.reindex(all_idx, fill_value=0)
        cd = class_dist.reindex(all_idx, fill_value=0)
        tvd = 0.5 * (gd - cd).abs().sum()
        if tvd > t:
            failing += 1
    return {"num_classes": num_classes, "failing_classes": failing, "failing_fraction": failing / num_classes if num_classes > 0 else 0}

def apply_differential_privacy(df, numeric_cols, epsilon):
    df2 = df.copy()
    scale = 1.0 / epsilon
    for col in numeric_cols:
        if col in df2.columns:
            noise = np.random.laplace(0, scale, size=len(df2))
            is_int = pd.api.types.is_integer_dtype(df2[col]) or all(float(x).is_integer() for x in df2[col].dropna())
            if is_int:
                df2[col + "_dp"] = (df2[col] + noise).round().clip(lower=0).astype(int)
            else:
                df2[col + "_dp"] = df2[col] + noise
    return df2

# ------------------------------
# Streamlit UI
# ------------------------------

st.set_page_config(page_title="PII Anonymizer Advanced", layout="wide")

# Custom Dark Theme
st.markdown("""
    <style>
    body {
        background-color: #0f172a;
        color: #e2e8f0;
    }
    .main {
        background-color: #1e293b;
        padding: 2rem;
        border-radius: 10px;
    }
    .stSidebar {
        background-color: #111827;
    }
    .stButton>button {
        background-color: #3b82f6;
        color: white;
        font-weight: bold;
        border-radius: 8px;
        padding: 0.6rem 1.2rem;
        border: none;
    }
    .stButton>button:hover {
        background-color: #2563eb;
    }
    h1, h2, h3, h4 {
        color: #93c5fd;
    }
    </style>
""", unsafe_allow_html=True)

st.markdown(
    '<div style="background: linear-gradient(90deg, #0f172a 0%, #1e293b 100%); padding: 1.5rem; border-radius: 12px;">'
    '<h1 style="color:#93c5fd;">PII Anonymizer — Advanced Streamlit Demo</h1>'
    '<div style="color:#e2e8f0;">Upload a CSV file containing PII-like data and apply privacy-preserving techniques.</div>'
    '</div>',
    unsafe_allow_html=True
)

uploaded_file = st.file_uploader("Upload CSV dataset", type=["csv"])

if uploaded_file:
    df_raw = pd.read_csv(uploaded_file)
    st.markdown('<h3 style="color:#60a5fa;">Original Dataset Preview</h3>', unsafe_allow_html=True)
    st.dataframe(df_raw.head(10))
else:
    st.markdown('<div style="color:#38bdf8; font-weight:bold;">Upload a CSV to begin, or use the sample dataset below.</div>', unsafe_allow_html=True)
    np.random.seed(42)
    names = [f"Person_{i+1}" for i in range(20)]
    df_raw = pd.DataFrame({
        "Name": names,
        "Age": np.random.randint(20, 80, 20),
        "Gender": np.random.choice(["M", "F"], 20),
        "Zip": np.random.choice([56001, 56002, 56003, 56004, 56005], 20),
        "Diagnosis": np.random.choice(["Flu", "Diabetes", "COVID", "Healthy"], 20)
    })
    st.dataframe(df_raw.head(10))

st.sidebar.markdown('<h2 style="color:#60a5fa;">Settings</h2>', unsafe_allow_html=True)

available_cols = df_raw.columns.tolist()
df_anon = df_raw.copy()
if 'Name' in available_cols:
    df_anon = df_anon.drop(columns=['Name'])
    available_cols.remove('Name')
    st.sidebar.markdown('<span style="color:#38bdf8;"><b>Name column (Direct PII) has been dropped for anonymization.</b></span>', unsafe_allow_html=True)

current_cols = df_anon.columns.tolist()
default_qi = [c for c in ["Age", "Gender", "Zip"] if c in current_cols]
quasi_identifiers = st.sidebar.multiselect("Select Quasi-Identifiers (QI)", current_cols, default=default_qi)

if "Diagnosis" in current_cols:
    default_sensitive = "Diagnosis"
elif len(current_cols) > 0:
    default_sensitive = current_cols[-1]
else:
    default_sensitive = None

sensitive_attr = st.sidebar.selectbox("Select Sensitive Attribute", current_cols,
    index=current_cols.index(default_sensitive) if default_sensitive in current_cols else 0)

numeric_cols_all = [c for c in current_cols if pd.api.types.is_numeric_dtype(df_anon[c])]
default_numeric = [c for c in ["Age"] if c in numeric_cols_all]
numeric_cols = st.sidebar.multiselect("Numeric Columns for Differential Privacy", numeric_cols_all, default=default_numeric)

k = st.sidebar.slider("k (k-anonymity)", 2, 10, 3)
l = st.sidebar.slider("l (l-diversity)", 1, 5, 2)
t = st.sidebar.slider("t (t-closeness)", 0.0, 1.0, 0.25, step=0.05)
epsilon = st.sidebar.slider("ε (Differential Privacy)", 0.1, 5.0, 1.0, step=0.1)

if st.button("Apply Anonymization & Evaluate Risk"):
    with st.spinner("Applying privacy techniques..."):
        if not quasi_identifiers:
            st.markdown('<div style="color:#f87171; font-weight:bold;">Please select at least one quasi-identifier before applying anonymization.</div>', unsafe_allow_html=True)
            st.stop()

        risk_before = reidentification_risk(df_anon, quasi_identifiers)
        an_k, stats_k, qi_cols_anonymized = apply_k_anonymity(df_anon, quasi_identifiers, k)
        l_stats = l_diversity_check(an_k, qi_cols_anonymized, sensitive_attr, l)
        t_stats = t_closeness_check(an_k, qi_cols_anonymized, sensitive_attr, t)
        an_dp = apply_differential_privacy(an_k, numeric_cols, epsilon)
        risk_after = reidentification_risk(an_dp, qi_cols_anonymized)

    st.markdown('<div style="color:#22d3ee; font-weight:bold;">Anonymization Completed</div>', unsafe_allow_html=True)

    st.markdown('<h3 style="color:#60a5fa;">Risk Evaluation Comparison</h3>', unsafe_allow_html=True)
    col1, col2 = st.columns(2)
    with col1:
        st.json(risk_before)
    with col2:
        st.json(risk_after)

    st.markdown('<h3 style="color:#60a5fa;">k-Anonymity & Diversity Metrics</h3>', unsafe_allow_html=True)
    st.markdown(f'<div style="color:#e2e8f0;"><b>Target k:</b> {k}, achieved min class size: {stats_k["min_eq_size"]}</div>', unsafe_allow_html=True)
    st.markdown(f'<div style="color:#e2e8f0;"><b>k-Anonymity Stats:</b> {stats_k}</div>', unsafe_allow_html=True)
    st.markdown(f'<div style="color:#e2e8f0;"><b>l-Diversity Stats:</b> {l_stats}</div>', unsafe_allow_html=True)
    st.markdown(f'<div style="color:#e2e8f0;"><b>t-Closeness Stats:</b> {t_stats}</div>', unsafe_allow_html=True)

    st.markdown('<h3 style="color:#60a5fa;">Anonymized Dataset (Top 10 Rows)</h3>', unsafe_allow_html=True)
    st.dataframe(an_dp.head(10))

    csv = an_dp.to_csv(index=False).encode('utf-8')
    st.download_button("Download Anonymized CSV", csv, "anonymized_dataset.csv", "text/csv")

st.markdown('<hr style="border:1px solid #1e293b;">', unsafe_allow_html=True)
st.markdown('<div style="color:#64748b;">Educational demo — for learning only. Use professional anonymization libraries for production.</div>', unsafe_allow_html=True)