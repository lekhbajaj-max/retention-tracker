import streamlit as st
import pandas as pd
from thefuzz import process, fuzz

st.title("Therapist Retention Dashboard")

# 1. File Upload
uploaded_file = st.file_uploader("Upload your session data (CSV or Excel)", type=["csv", "xlsx"])

if uploaded_file is not None:
    # Read the file
    if uploaded_file.name.endswith('.csv'):
        df = pd.read_csv(uploaded_file)
    else:
        df = pd.read_excel(uploaded_file)

    # Standardize column names
    df.columns = df.columns.str.strip().str.lower()
    
    # Locate columns
    try:
        client_col = [col for col in df.columns if 'client' in col][0]
        session_col = [col for col in df.columns if 'session' in col][0]
    except IndexError:
        st.error("Could not find 'Client' or 'Session' columns. Please check your sheet headers.")
        st.stop()

    # Drop blanks and clean strings
    df = df.dropna(subset=[client_col, session_col])
    df[client_col] = df[client_col].astype(str).str.strip().str.title()
    df[session_col] = pd.to_numeric(df[session_col], errors='coerce')
    df = df.dropna(subset=[session_col]) # Drop if session number isn't a valid number

    st.markdown("---")
    st.header("1. Data Clarification: Merge Similar Names")
    st.write("The app has scanned for typos. Review the suggested standardizations below. **You can click and edit the 'Standardized Name' column directly** if you want to change how clients are grouped.")
    
    # Fuzzy Matching Logic
    unique_names = df[client_col].unique()
    mapping = []
    processed_names = set()
    
    for name in unique_names:
        if name not in processed_names:
            # Find names that are at least 85% similar
            matches = process.extract(name, unique_names, scorer=fuzz.token_sort_ratio, limit=10)
            for match_name, score in matches:
                if score >= 85: 
                    if match_name not in processed_names:
                        mapping.append({"Original Name": match_name, "Standardized Name": name})
                        processed_names.add(match_name)
                        
    mapping_df = pd.DataFrame(mapping)
    
    # Interactive Data Editor
    edited_mapping = st.data_editor(mapping_df, hide_index=True, use_container_width=True)
    
    # Create dictionary from user's edits and apply to main data
    name_dict = dict(zip(edited_mapping["Original Name"], edited_mapping["Standardized Name"]))
    df["Final_Client_Name"] = df[client_col].map(name_dict).fillna(df[client_col])

    st.markdown("---")
    st.header("2. Retention Results")

    # Group by the NEW cleaned names
    max_sessions = df.groupby("Final_Client_Name")[session_col].max().reset_index()
    max_sessions.columns = ['Client', 'Max_Session']

    total_clients = len(max_sessions)
    overall_avg = max_sessions['Max_Session'].mean()

    # Buckets
    bucket_1_3 = len(max_sessions[max_sessions['Max_Session'] <= 3])
    bucket_4_5 = len(max_sessions[(max_sessions['Max_Session'] >= 4) & (max_sessions['Max_Session'] <= 5)])
    bucket_gt_5 = len(max_sessions[max_sessions['Max_Session'] > 5])

    # Display Metrics
    col1, col2 = st.columns(2)
    col1.metric("Total Unique Clients", total_clients)
    col2.metric("Average Sessions / Client", f"{overall_avg:.1f}")

    metrics_data = {
        "Session Bucket": ["1 - 3 Sessions", "4 - 5 Sessions", "> 5 Sessions"],
        "Client Count": [bucket_1_3, bucket_4_5, bucket_gt_5],
        "Percentage": [
            f"{(bucket_1_3 / total_clients) * 100:.1f}%" if total_clients else "0%",
            f"{(bucket_4_5 / total_clients) * 100:.1f}%" if total_clients else "0%",
            f"{(bucket_gt_5 / total_clients) * 100:.1f}%" if total_clients else "0%"
        ]
    }
    st.table(pd.DataFrame(metrics_data))
    
    with st.expander("View Final Client Data (Click to expand)"):
        st.dataframe(max_sessions.sort_values(by="Max_Session", ascending=False), hide_index=True)
