import sqlite3
from datetime import date
import streamlit as st
import pandas as pd
import plotly.express as px

st.set_page_config(
    page_title="Daily Water & Electricity Calculator",
    page_icon="⚡",
    layout="wide"
)

# ==========================================
# GLOBAL AVERAGES (Easy to customize)
# ==========================================
# Approximate global per-person residential daily averages:
GLOBAL_AVG_WATER_GAL = 40.0     # ~150 liters/day per person
GLOBAL_AVG_ELEC_WH = 3500.0     # 3.5 kWh/day per person

# ==========================================
# DEVICE RATES FROM YOUR LIST
# ==========================================
WATER_DEVICES = {
    "Showerheads": (2.0, "minutes per day"),
    "Bathroom Faucets": (1.3, "minutes per day"),
    "Kitchen Faucets": (2.5, "minutes per day"),
    "Toilets": (2.5, "flushes per day"),
    "Washing Machines": (4.0, "minutes per day"),
    "Dishwashers": (3.0, "minutes per day"),
}

ELECTRICITY_DEVICES = {
    "Smartphone": 13.0,
    "Tablet": 5.0,
    "Laptop": 70.0,
    "Desktop": 250.0,
    "Fan": 75.0,
    "Headphones": 0.05,
    "Smartwatches": 0.05,
    "Smart speakers": 7.0,
    "Router": 20.0,
    "Refrigerator": 300.0,
    "Microwave": 900.0,
    "Stove": 5000.0,
}

# ==========================================
# DATABASE SETUP (SQLite)
# ==========================================
DB_FILE = "usage_history.db"


def init_db():
    with sqlite3.connect(DB_FILE) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS daily_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_name TEXT NOT NULL,
                log_date TEXT NOT NULL,
                water_gal REAL NOT NULL,
                elec_wh REAL NOT NULL,
                UNIQUE(user_name, log_date)
            )
        """)


def save_daily_log(user_name: str, log_date: date, water_gal: float, elec_wh: float):
    with sqlite3.connect(DB_FILE) as conn:
        conn.execute("""
            INSERT INTO daily_logs (user_name, log_date, water_gal, elec_wh)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(user_name, log_date) DO UPDATE SET
                water_gal = excluded.water_gal,
                elec_wh = excluded.elec_wh
        """, (user_name, log_date.isoformat(), water_gal, elec_wh))


def load_user_history(user_name: str) -> pd.DataFrame:
    with sqlite3.connect(DB_FILE) as conn:
        df = pd.read_sql_query(
            """
            SELECT log_date AS Date, water_gal AS "Water (gal)",
                   elec_wh AS "Electricity (Wh)"
            FROM daily_logs
            WHERE user_name = ?
            ORDER BY log_date ASC
            """,
            conn,
            params=(user_name,)
        )
    return df


def delete_user_entry(user_name: str, log_date_str: str):
    with sqlite3.connect(DB_FILE) as conn:
        conn.execute(
            "DELETE FROM daily_logs WHERE user_name = ? AND log_date = ?",
            (user_name, log_date_str)
        )


init_db()

# Initialize session state
if "step" not in st.session_state:
    st.session_state.step = "welcome"
if "user_name" not in st.session_state:
    st.session_state.user_name = ""


def go_to_calculator():
    if st.session_state.name_input.strip():
        st.session_state.user_name = st.session_state.name_input.strip()
        st.session_state.step = "calculator"
    else:
        st.warning("Please enter your name to continue.")


def go_to_welcome():
    st.session_state.step = "welcome"


# ==========================================
# STEP 1: WELCOME & NAME INPUT
# ==========================================
if st.session_state.step == "welcome":
    st.title(" Daily Water & Electricity Calculator")
    st.markdown(
        "Enter your name to log your daily usage, compare your habits across days, "
        "and see how your consumption compares to the **global average**."
    )
    st.divider()

    with st.form("welcome_form"):
        st.text_input("What is your name?", placeholder="e.g., Alex", key="name_input")
        submitted = st.form_submit_button("Continue to Calculator →", type="primary")
        if submitted:
            go_to_calculator()
            st.rerun()


# ==========================================
# STEP 2: MAIN APP (LOG + COMPARE TABS)
# ==========================================
elif st.session_state.step == "calculator":
    col_title, col_btn = st.columns([5, 1])
    with col_title:
        st.title(f"Hello, {st.session_state.user_name}!")
    with col_btn:
        st.write("")
        if st.button("← Change Name"):
            go_to_welcome()
            st.rerun()

    tab_log, tab_compare = st.tabs(["📝 Log Daily Usage", "📈 Compare Days & Global Average"])

    # ------------------------------------------
    # TAB 1: LOG DAILY USAGE
    # ------------------------------------------
    with tab_log:
        st.markdown("Select a date and enter how long you used each device. Saving the same date updates that day's record.")

        with st.form("usage_form"):
            selected_date = st.date_input("Date for this log", value=date.today())
            st.divider()

            water_col, elec_col = st.columns(2)

            # Water Inputs
            water_inputs = {}
            with water_col:
                st.subheader("💧 Water Usage")
                for device, (rate, unit_label) in WATER_DEVICES.items():
                    unit_type = "gpf" if device == "Toilets" else "gpm"
                    water_inputs[device] = st.number_input(
                        f"{device} ({unit_label}) — {rate} {unit_type}",
                        min_value=0.0,
                        value=0.0,
                        step=1.0,
                        key=f"water_{device}"
                    )

            # Electricity Inputs
            elec_inputs = {}
            with elec_col:
                st.subheader("⚡ Electricity Usage")
                for device, rate in ELECTRICITY_DEVICES.items():
                    elec_inputs[device] = st.number_input(
                        f"{device} (hours per day) — {rate} Wh",
                        min_value=0.0,
                        max_value=24.0,
                        value=0.0,
                        step=0.5,
                        key=f"elec_{device}"
                    )

                st.markdown("**Lightbulbs (60 Wh each)**")
                lb_col1, lb_col2 = st.columns(2)
                with lb_col1:
                    num_lightbulbs = st.number_input(
                        "How many lightbulbs do you use in your day?",
                        min_value=0,
                        value=0,
                        step=1,
                        key="num_lightbulbs"
                    )
                with lb_col2:
                    lightbulb_hours = st.number_input(
                        "Average hours used per lightbulb",
                        min_value=0.0,
                        max_value=24.0,
                        value=1.0,
                        step=0.5,
                        key="lightbulb_hours"
                    )

            calculate = st.form_submit_button(
                "Calculate & Save Day", type="primary", use_container_width=True
            )

        if calculate:
            water_results = {d: water_inputs[d] * r for d, (r, _) in WATER_DEVICES.items()}
            total_water_gal = sum(water_results.values())

            elec_results = {d: elec_inputs[d] * r for d, r in ELECTRICITY_DEVICES.items()}
            elec_results["Lightbulbs"] = num_lightbulbs * lightbulb_hours * 60.0
            total_elec_wh = sum(elec_results.values())
            total_elec_kwh = total_elec_wh / 1000.0

            # Save to SQLite database
            save_daily_log(
                st.session_state.user_name,
                selected_date,
                total_water_gal,
                total_elec_wh
            )

            st.success(f"Saved usage for **{selected_date.isoformat()}**! Check the **Compare Days & Global Average** tab to track your progress.")
            st.divider()

            # Metrics compared to global averages
            water_diff = total_water_gal - GLOBAL_AVG_WATER_GAL
            elec_diff = total_elec_wh - GLOBAL_AVG_ELEC_WH

            m1, m2 = st.columns(2)
            m1.metric(
                "Daily Water Usage",
                f"{total_water_gal:,.2f} gal",
                f"{water_diff:+.1f} gal vs global avg ({GLOBAL_AVG_WATER_GAL} gal)",
                delta_color="inverse"
            )
            m2.metric(
                "Daily Electricity Usage",
                f"{total_elec_wh:,.1f} Wh ({total_elec_kwh:,.2f} kWh)",
                f"{elec_diff:+.1f} Wh vs global avg ({GLOBAL_AVG_ELEC_WH:,.0f} Wh)",
                delta_color="inverse"
            )

            # Breakdown Charts for the logged day
            chart_col1, chart_col2 = st.columns(2)
            with chart_col1:
                water_df = pd.DataFrame({
                    "Device": list(water_results.keys()),
                    "Gallons": list(water_results.values())
                })
                water_active = water_df[water_df["Gallons"] > 0]
                if not water_active.empty:
                    fig_water = px.pie(
                        water_active,
                        names="Device",
                        values="Gallons",
                        title=f"Water Breakdown ({selected_date})",
                        hole=0.4,
                        color_discrete_sequence=px.colors.sequential.Blues_r
                    )
                    st.plotly_chart(fig_water, use_container_width=True)
                else:
                    st.info("No water usage entered for this day.")

            with chart_col2:
                elec_df = pd.DataFrame({
                    "Device": list(elec_results.keys()),
                    "Wh": list(elec_results.values())
                })
                elec_active = elec_df[elec_df["Wh"] > 0].sort_values(by="Wh", ascending=True)
                if not elec_active.empty:
                    fig_elec = px.bar(
                        elec_active,
                        x="Wh",
                        y="Device",
                        orientation="h",
                        title=f"Electricity Breakdown ({selected_date})",
                        color="Wh",
                        color_continuous_scale="YlOrRd"
                    )
                    fig_elec.update_layout(coloraxis_showscale=False)
                    st.plotly_chart(fig_elec, use_container_width=True)
                else:
                    st.info("No electricity usage entered for this day.")

    # ------------------------------------------
    # TAB 2: COMPARE DAYS & GLOBAL AVERAGE
    # ------------------------------------------
    with tab_compare:
        history_df = load_user_history(st.session_state.user_name)

        if history_df.empty:
            st.info("No days recorded yet. Log at least one day in the **Log Daily Usage** tab to see comparisons here.")
        else:
            avg_water = history_df["Water (gal)"].mean()
            avg_elec = history_df["Electricity (Wh)"].mean()

            st.subheader(f"🌍 {st.session_state.user_name}'s Daily Average vs. Global Average")
            k1, k2, k3 = st.columns(3)
            k1.metric("Days Logged", len(history_df))
            k2.metric(
                "Your Avg Water / Day",
                f"{avg_water:,.1f} gal",
                f"{avg_water - GLOBAL_AVG_WATER_GAL:+.1f} gal vs global avg ({GLOBAL_AVG_WATER_GAL} gal)",
                delta_color="inverse"
            )
            k3.metric(
                "Your Avg Electricity / Day",
                f"{avg_elec:,.1f} Wh",
                f"{avg_elec - GLOBAL_AVG_ELEC_WH:+.1f} Wh vs global avg ({GLOBAL_AVG_ELEC_WH:,.0f} Wh)",
                delta_color="inverse"
            )

            st.divider()

            # Multi-Day Trend Charts with Global Average Reference Line
            c1, c2 = st.columns(2)

            with c1:
                fig_w_trend = px.line(
                    history_df,
                    x="Date",
                    y="Water (gal)",
                    markers=True,
                    title="Daily Water Usage vs. Global Average"
                )
                fig_w_trend.add_hline(
                    y=GLOBAL_AVG_WATER_GAL,
                    line_dash="dash",
                    line_color="red",
                    annotation_text=f"Global Avg ({GLOBAL_AVG_WATER_GAL} gal)",
                    annotation_position="top left"
                )
                st.plotly_chart(fig_w_trend, use_container_width=True)

            with c2:
                fig_e_trend = px.line(
                    history_df,
                    x="Date",
                    y="Electricity (Wh)",
                    markers=True,
                    title="Daily Electricity Usage vs. Global Average"
                )
                fig_e_trend.add_hline(
                    y=GLOBAL_AVG_ELEC_WH,
                    line_dash="dash",
                    line_color="orange",
                    annotation_text=f"Global Avg ({GLOBAL_AVG_ELEC_WH:,.0f} Wh)",
                    annotation_position="top left"
                )
                st.plotly_chart(fig_e_trend, use_container_width=True)

            # Compare Two Specific Days Side-by-Side
            if len(history_df) >= 2:
                st.divider()
                st.subheader("🔍 Compare Two Specific Days")
                dates = history_df["Date"].tolist()
                d_col1, d_col2 = st.columns(2)
                with d_col1:
                    day_a = st.selectbox("First Day", dates, index=0)
                with d_col2:
                    day_b = st.selectbox("Second Day", dates, index=len(dates) - 1)

                row_a = history_df[history_df["Date"] == day_a].iloc[0]
                row_b = history_df[history_df["Date"] == day_b].iloc[0]

                comp1, comp2 = st.columns(2)
                comp1.metric(
                    f"Water ({day_b} vs {day_a})",
                    f"{row_b['Water (gal)']:,.1f} gal",
                    f"{row_b['Water (gal)'] - row_a['Water (gal)']:+.1f} gal",
                    delta_color="inverse"
                )
                comp2.metric(
                    f"Electricity ({day_b} vs {day_a})",
                    f"{row_b['Electricity (Wh)']:,.1f} Wh",
                    f"{row_b['Electricity (Wh)'] - row_a['Electricity (Wh)']:+.1f} Wh",
                    delta_color="inverse"
                )

            # History Table & Delete Option
            st.divider()
            st.subheader("📋 Saved Daily Records")
            st.dataframe(history_df, use_container_width=True, hide_index=True)

            with st.expander("Manage / Delete a Saved Day"):
                del_date = st.selectbox("Select a date to delete", history_df["Date"].tolist())
                if st.button("Delete Selected Day", type="secondary"):
                    delete_user_entry(st.session_state.user_name, del_date)
                    st.rerun()