import streamlit as st
import pandas as pd
import plotly.express as px
import os
import hashlib

# Safely attempt to import scipy for the statistical test
try:
    from scipy.stats import ttest_ind
    SCIPY_AVAILABLE = True
except ImportError:
    SCIPY_AVAILABLE = False

# Set page layout to wide
st.set_page_config(layout="wide")

st.title("🔬 Biomedical Science: Cohort Analytics Portal")
st.write("---")

# ==============================================================================
# 🧩 PHASE 1: LOAD AND AUTO-CLEAN INTEGRATED DATASETS
# ==============================================================================
@st.cache_data
def load_university_data():
    """Safely loads engagement tracking logs and structural lookup metadata files."""
    engagement_files = [
        "fact_weekly_engagement_1046-47.csv",
        "fact_weekly_engagement_1047-48.csv",
        "fact_weekly_engagement_1051-52.csv",
        "fact_weekly_engagement_1052-53.csv"
    ]
    
    eng_list = []
    for file in engagement_files:
        if os.path.exists(file):
            df = pd.read_csv(file)
            df_selected = df[['student_id', 'academic_year', 'week_number', 'module_code', 'attended_sessions', 'vle_logins']]
            eng_list.append(df_selected)
            
    if not eng_list:
        st.error("🚨 Critical Error: Could not find any weekly engagement CSV files!")
        return pd.DataFrame(), pd.DataFrame(), pd.DataFrame()
        
    all_engagement = pd.concat(eng_list, ignore_index=True)
    modules_df = pd.read_csv("dim_modules.csv") if os.path.exists("dim_modules.csv") else pd.DataFrame()
    progression_df = pd.read_csv("fact_progression.csv") if os.path.exists("fact_progression.csv") else pd.DataFrame()
    
    return all_engagement, modules_df, progression_df

def get_grade(mark):
    if pd.isna(mark): return "N/A"
    if mark >= 70: return "1st"
    if mark >= 60: return "2:1"
    if mark >= 50: return "2:2"
    if mark >= 40: return "3rd"
    return "Fail"

def highlight_performance_bands(row):
    mark = pd.to_numeric(row['avg_mark'], errors='coerce')
    if pd.isna(mark): return [''] * len(row)
    if mark < 40: return ['background-color: #ffcccc'] * len(row)
    if mark < 50: return ['background-color: #fff3cd'] * len(row)
    if mark < 60: return ['background-color: #d4edda'] * len(row)
    if mark < 70: return ['background-color: #b8e994'] * len(row)
    return ['background-color: #78e08f'] * len(row)

# Run data pipeline
eng_df, mod_df, prog_df = load_university_data()

if eng_df.empty or mod_df.empty or prog_df.empty:
    st.warning("Data files are missing.")
else:
    eng_df['student_id'] = eng_df['student_id'].astype(str)
    if 'student_id' in prog_df.columns:
        prog_df['student_id'] = prog_df['student_id'].astype(str)

    def assign_cohort(student_id):
        hash_val = int(hashlib.md5(student_id.encode('utf-8')).hexdigest(), 16)
        return "Elf" if hash_val % 2 != 0 else "Dwarf"

    eng_df['cohort'] = eng_df['student_id'].apply(assign_cohort)

    def assign_socioeconomic(student_id):
        hash_val = int(hashlib.md5((student_id + "_socio").encode('utf-8')).hexdigest(), 16)
        return (hash_val % 5) + 1

    eng_df['socioeconomic_rank'] = eng_df['student_id'].apply(assign_socioeconomic)
    if 'socioeconomic_rank' not in prog_df.columns:
        prog_df['socioeconomic_rank'] = eng_df['student_id'].apply(assign_socioeconomic)

    # Sidebar Filters
    st.sidebar.header("🏰 Stone Grove University Portal")
    selected_year = st.sidebar.selectbox("Select Academic Year", sorted(eng_df['academic_year'].unique()))
    
    biomed_keywords = 'biol|cell|mycol|pharm|physiol|patho|immun|genet|biochem|anatomy'
    biomed_modules_mask = mod_df['module_title'].str.lower().str.contains(biomed_keywords, na=False)
    biomed_titles = sorted(mod_df[biomed_modules_mask]['module_title'].unique())
    
    selected_title = st.sidebar.selectbox("Select Biomedical Module", biomed_titles)
    selected_code = mod_df[mod_df['module_title'] == selected_title]['module_code'].values[0]
    
    rank_filter = st.sidebar.selectbox("Filter by Socioeconomic Rank", ["All", "Rank 1", "Rank 2", "Rank 3", "Rank 4", "Rank 5"])
    selected_week = st.sidebar.slider("Select Term Week", 1, 6, 1)

    # --- TOP LEVEL TABS (Swapped Order) ---
    main_tab_dist, main_tab_analysis = st.tabs(["🗺️ Cohort Distribution", "📊 Analysis Workspace"])

    # --- TAB: DISTRIBUTION ---
    with main_tab_dist:
        st.markdown("### 🗺️ Cohort Population Distribution")
        
        st.markdown("#### Biomedical Science vs All Other Modules")
        full_data = eng_df.merge(mod_df, on='module_code')
        full_data['is_biomed'] = full_data['module_title'].str.lower().str.contains(biomed_keywords, na=False)
        full_data['Category'] = full_data['is_biomed'].apply(lambda x: "Biomedical Science" if x else "Other Modules")
        
        biomed_vs_other = full_data.groupby('Category')['student_id'].nunique().reset_index()
        fig_vs = px.pie(biomed_vs_other, values='student_id', names='Category', title="Population Ratio: Biomedical vs Other")
        fig_vs.update_traces(textinfo='value+percent')
        st.plotly_chart(fig_vs, use_container_width=True)
        
        st.markdown("---")
        
        st.markdown("#### Distribution within Biomedical Science")
        biomed_modules = mod_df[biomed_modules_mask]
        dist_data = eng_df.merge(biomed_modules, on='module_code')
        dist_summary = dist_data.groupby('module_title')['student_id'].nunique().reset_index()
        dist_summary.columns = ['Module', 'Student Count']
        
        fig_dist = px.pie(dist_summary, values='Student Count', names='Module', title="Population breakdown by Biomedical Module")
        fig_dist.update_traces(textinfo='value+percent')
        st.plotly_chart(fig_dist, use_container_width=True)

    with main_tab_analysis:
        # Filtering Logic
        filtered_engagement = eng_df[
            (eng_df['academic_year'] == selected_year) & 
            (eng_df['module_code'] == selected_code)
        ].copy()

        if rank_filter != "All":
            filtered_engagement = filtered_engagement[filtered_engagement['socioeconomic_rank'] == int(rank_filter.split()[1])]
        
        filtered_engagement = filtered_engagement[filtered_engagement['week_number'] == selected_week]

        merged_data = pd.merge(filtered_engagement, prog_df[['student_id', 'year_outcome', 'avg_mark', 'status']], on='student_id', how='left')
        merged_data['grade'] = merged_data['avg_mark'].apply(get_grade)

        st.subheader(f"Analysis Workspace: {selected_title} ({selected_year})")
        
        tab_metrics, tab_profiles = st.tabs(["📈 Metrics & Charts", "👥 Student Profiles"])

        # --- TAB: METRICS ---
        with tab_metrics:
            target_metric = st.selectbox("📈 Select Chart", ["Pass Grades & Outcomes", "Attendance Records", "Average VLE Clicks"])
            
            if not merged_data.empty:
                if target_metric == "Pass Grades & Outcomes":
                    st.markdown("### 📊 Cohort Performance Statistics")
                    data_elf = merged_data[merged_data['cohort'] == "Elf"]['avg_mark'].dropna()
                    data_dwarf = merged_data[merged_data['cohort'] == "Dwarf"]['avg_mark'].dropna()
                    
                    stats_list = []
                    for label, data in [("Elf", data_elf), ("Dwarf", data_dwarf)]:
                        if not data.empty:
                            stats_list.append({
                                "Cohort": label, "Total": len(data), "Mean": f"{data.mean():.2f}",
                                "Median": f"{data.median():.2f}", "Q1": f"{data.quantile(0.25):.2f}",
                                "Q3": f"{data.quantile(0.75):.2f}", "IQR": f"{(data.quantile(0.75) - data.quantile(0.25)):.2f}"
                            })
                    if stats_list: st.table(pd.DataFrame(stats_list))
                    
                    if SCIPY_AVAILABLE and len(data_elf) > 1 and len(data_dwarf) > 1:
                        t_stat, p_val = ttest_ind(data_elf, data_dwarf, equal_var=False)
                        if p_val < 0.05: st.success(f"✅ Statistically Significant Difference: p = {p_val:.4f}")
                        else: st.info(f"⚠️ No Statistically Significant Difference: p = {p_val:.4f}")

                    col_elf, col_dwarf = st.columns(2)
                    for col, cohort_name, color_seq, title_prefix in [(col_elf, "Elf", ['#2ECC71'], "Elven"), (col_dwarf, "Dwarf", ['#E67E22'], "Dwarven")]:
                        with col:
                            data = merged_data[merged_data['cohort'] == cohort_name]
                            if not data.empty:
                                fig = px.box(data, y="avg_mark", title=f"{title_prefix} Performance", color_discrete_sequence=color_seq)
                                st.plotly_chart(fig, use_container_width=True)

                elif target_metric == "Attendance Records":
                    st.markdown("### 📝 Attendance Summary")
                    summary_data = []
                    for cohort in ["Elf", "Dwarf"]:
                        c_data = merged_data[merged_data['cohort'] == cohort]
                        if not c_data.empty:
                            total_attended = int(c_data['attended_sessions'].sum())
                            total_possible = len(c_data) * 6
                            pct = (total_attended / total_possible) * 100
                            summary_data.append({
                                "Cohort": cohort, 
                                "Attendance Rate": f"{pct:.2f}% ({total_attended}/{total_possible})", 
                                "Total Students": len(c_data)
                            })
                    st.table(pd.DataFrame(summary_data))
                    
                    col_elf, col_dwarf = st.columns(2)
                    for col, cohort_name, color_val, title_prefix in [(col_elf, "Elf", '#2ECC71', "Elven"), (col_dwarf, "Dwarf", '#E67E22', "Dwarven")]:
                        with col:
                            data = merged_data[merged_data['cohort'] == cohort_name]
                            if not data.empty:
                                df_counts = data['attended_sessions'].value_counts().reindex(range(0, 7), fill_value=0).reset_index()
                                df_counts.columns = ['attended_sessions', 'count']
                                fig = px.bar(df_counts, x='attended_sessions', y='count', title=f"{title_prefix} Attendance Distribution", color_discrete_sequence=[color_val])
                                fig.update_xaxes(tickmode='linear', tick0=0, dtick=1, range=[-0.5, 6.5])
                                st.plotly_chart(fig, use_container_width=True)

                else: # Average VLE Clicks
                    col_elf, col_dwarf = st.columns(2)
                    for col, cohort_name, color_val, title_prefix in [(col_elf, "Elf", '#2ECC71', "Elven"), (col_dwarf, "Dwarf", '#E67E22', "Dwarven")]:
                        with col:
                            data = merged_data[merged_data['cohort'] == cohort_name]
                            if not data.empty:
                                df_counts = data['vle_logins'].value_counts().reset_index()
                                df_counts.columns = ['vle_logins', 'count']
                                df_counts = df_counts.sort_values(by='vle_logins')
                                fig = px.bar(df_counts, x='vle_logins', y='count', title=f"{title_prefix} VLE Clicks", color_discrete_sequence=[color_val])
                                st.plotly_chart(fig, use_container_width=True)

        # --- TAB: PROFILES ---
        with tab_profiles:
            st.markdown("### 👤 Individual Student Profiles")
            st.info("💡 **Key:** 🔴 Fail (<40), 🟡 3rd (40-49), 🟢 2:2 (50-59), 🟢 2:1 (60-69), 🟢 1st (70+).")
            
            if not merged_data.empty:
                col_elf, col_dwarf = st.columns(2)
                cols_to_display = ['student_id', 'vle_logins', 'attended_sessions', 'year_outcome', 'avg_mark']
                
                with col_elf:
                    st.markdown("#### 🧝 Elves")
                    st.dataframe(
                        merged_data[merged_data['cohort'] == "Elf"][cols_to_display]
                        .style.apply(highlight_performance_bands, axis=1)
                        .format({'avg_mark': '{:.2f}'}), 
                        use_container_width=True, 
                        hide_index=True
                    )
                with col_dwarf:
                    st.markdown("#### 🧔 Dwarves")
                    st.dataframe(
                        merged_data[merged_data['cohort'] == "Dwarf"][cols_to_display]
                        .style.apply(highlight_performance_bands, axis=1)
                        .format({'avg_mark': '{:.2f}'}), 
                        use_container_width=True, 
                        hide_index=True
                    )

                st.markdown("---")
                grade_order = ["1st", "2:1", "2:2", "3rd", "Fail"]
                grade_counts = merged_data.groupby(['cohort', 'grade']).size().unstack(fill_value=0).reindex(columns=grade_order, fill_value=0)
                current_index = grade_counts.index.tolist()
                new_order = [c for c in ['Elf', 'Dwarf'] if c in current_index]
                st.table(grade_counts.reindex(new_order))
                