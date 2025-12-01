import streamlit as st
import pandas as pd
import json
import altair as alt
import openpyxl
import time



st.set_page_config(page_title="VRC Voice Model Dashboard", layout="wide")

st.title("🎙️ VRC Voice Model Performance Dashboard")
st.caption("Analyze wakeup accuracy, false triggers, and performance of multiple VRC devices under test.")

# --- Sidebar: File upload ---
st.sidebar.header("⚙️ Controls")
uploaded_file = st.sidebar.file_uploader("📂 Upload VRC Test Report (JSON)", type=["json"])

# --- If no file uploaded ---
if uploaded_file is None:
    st.info("""
    👋 Welcome to the **VRC Voice Model Performance Dashboard**  
    Upload a **VRC test report JSON file** from your mobile test server to start analysis.  
    This report contains detected wakeups, commands, and device data.
    """)
else:
    try:
        # --- Load JSON Data ---
        data = json.load(uploaded_file)
        commands = pd.DataFrame(data.get("commands", []))
        devices = pd.DataFrame(data.get("devices", []))
        test_info = data.get("test", {})

        st.success("✅ Report loaded successfully!")

        # --- Sidebar Filters ---
        st.sidebar.subheader("🔍 Filters")

        # Normalize column names (to handle case inconsistencies)
        if not devices.empty:
            devices.columns = [col.strip().lower() for col in devices.columns]

        # 1️⃣ Voice Model Version Filter (always visible)
        if not devices.empty and "modelversion" in devices.columns:
            model_versions = sorted(devices["modelversion"].dropna().unique())
        else:
            # fallback: show dummy option if column missing
            model_versions = ["Unknown"]

        selected_versions = st.sidebar.multiselect(
            "🎧 Select Voice Model Version",
            options=model_versions,
            default=model_versions
        )

        # Filter devices & get valid MACs
        if not devices.empty and "modelversion" in devices.columns:
            valid_macs = devices[devices["modelversion"].isin(selected_versions)]["mac"].unique()
        else:
            valid_macs = commands["mac"].unique() if "mac" in commands else []

        # 2️⃣ Command filter
        cmd_filter = st.sidebar.multiselect(
            "🎤 Select Command",
            options=sorted(commands["cmd"].unique()) if "cmd" in commands else [],
            default=sorted(commands["cmd"].unique()) if "cmd" in commands else [],
        )

        # 3️⃣ Device MAC filter
        mac_filter = st.sidebar.multiselect(
            "🧩 Select Device MAC",
            options=sorted(valid_macs),
            default=list(valid_macs),
        )

        # Apply filters
        filtered = commands[
            (commands["mac"].isin(mac_filter)) &
            (commands["cmd"].isin(cmd_filter))
        ]

        # --- TEST HEADER ---
        test_id = test_info.get("testId", "N/A")

        # Start & End timestamps
        start_ts = test_info.get("startTimestamp")
        end_ts = test_info.get("endTimestamp")

        # Date formatting
        if start_ts:
            test_date = pd.to_datetime(start_ts, unit="ms").strftime("%Y-%m-%d")
        else:
            test_date = "N/A"

        # Duration calculation
        if start_ts and end_ts:
            duration_ms = end_ts - start_ts
            duration_sec = int(duration_ms / 1000)
            duration_str = time.strftime("%H:%M:%S", time.gmtime(duration_sec))
        else:
            duration_str = "N/A"

        # Render with pill badge for duration
        st.markdown(
            f"""
            <div style='display: flex; justify-content: space-between; align-items: center;
                        padding: 0.6em 1em; background-color: #f8f9fa;
                        border-radius: 10px; border: 1px solid #e0e0e0;'>
                <div>
                    <h3 style='margin: 0; color: #333;'>📋 Test ID: {test_id}</h3>
                    <p style='margin: 0; font-size: 1.1em; color: #555;'>🗓️ Date: {test_date}               ⏱️ Duration: {duration_str} </p>
                </div>
            </div>
            """,
            unsafe_allow_html=True
        )
        # --- Overview Section ---
        st.subheader("🎯 Test Overview")
        col3, col4, col5 = st.columns(3)

        col3.metric("Total Devices", len(devices))
        col4.metric("Total Commands Triggered", len(filtered))

        if not filtered.empty:
            most_active = filtered["mac"].value_counts().idxmax()
            count = filtered["mac"].value_counts().max()

            # Get device info for most active MAC
            device_info = devices[devices["mac"] == most_active].iloc[0] if not devices.empty else None
            model_name = device_info["model"] if device_info is not None and "model" in device_info else "N/A"
            model_version = device_info["modelversion"] if device_info is not None and "modelversion" in device_info else "N/A"

            col5.metric("Most Active Device", f"{most_active}", f"{count} triggers")
            with col5:
                st.caption(f"🧠 Model: {model_name} (v{model_version})")
        else:
            col5.metric("Most Active Device", "N/A")
            with col5:
                st.caption("🧠 Model: N/A")

        st.divider()

        # --- Command Frequency ---
        st.subheader("🎛️ Command Frequency")
        st.write("Shows how many times each voice command was detected across all selected devices.")
        if not filtered.empty:
            cmd_chart = alt.Chart(filtered).mark_bar().encode(
                x=alt.X("cmd:N", title="Voice Command"),
                y=alt.Y("count():Q", title="Detection Count"),
                color="cmd:N",
                tooltip=["cmd", "count()"]
            ).properties(height=400)
            st.altair_chart(cmd_chart, use_container_width=True)
        else:
            st.info("No command data available for the selected filters.")

        st.divider()

        # --- Device Activity ---
        st.subheader("🧩 Device Activity Summary")
        st.write("Number of wakeups or detected commands per device.")
        if not filtered.empty:
            activity = filtered["mac"].value_counts().reset_index()
            activity.columns = ["Device MAC", "Trigger Count"]
            st.bar_chart(activity.set_index("Device MAC"))
        else:
            st.info("No device activity data to display.")

        st.divider()

        # --- Energy vs Score ---
        st.subheader("⚡ Energy vs Score Analysis")
        st.write("Visualize detection strength and confidence — high energy with low score may indicate false wakeups.")
        if "energy" in filtered and "score" in filtered:
            scatter = alt.Chart(filtered).mark_circle(size=60).encode(
                x=alt.X("energy:Q", title="Energy"),
                y=alt.Y("score:Q", title="Score"),
                color="cmd:N",
                tooltip=["cmd", "mac", "energy", "score", "timestamp"]
            ).interactive()
            st.altair_chart(scatter, use_container_width=True)
        else:
            st.info("Energy or score data missing for scatter plot.")

        st.divider()

                # --- Command Timeline ---
        st.subheader("⏱️ Command Timeline")
        st.write("Shows when each command was detected over time. Useful for spotting patterns, bursts, or delays.")

        # Ensure timestamp is present
        if "timestamp" in filtered.columns:
            try:
                # Convert timestamp (ms → datetime)
                filtered["time"] = pd.to_datetime(filtered["timestamp"], unit="ms")

                # Create chart
                timeline = (
                    alt.Chart(filtered)
                    .mark_circle(size=60)
                    .encode(
                        x=alt.X("time:T", title="Time"),
                        y=alt.Y("cmd:N", title="Command"),
                        color="cmd:N",
                        tooltip=["cmd", "mac", "time", "energy", "score"]
                    )
                    .properties(height=400)
                    .interactive()
                )

                st.altair_chart(timeline, use_container_width=True)

            except Exception as e:
                st.error(f"Failed to generate timeline: {e}")

        else:
            st.info("Timestamp field not available for timeline chart.")

        st.divider()


        # --- Device Details Table ---
        st.subheader("🧠 Connected Device Details")
        st.dataframe(devices)

    except Exception as e:
        st.error(f"❌ Failed to load report: {e}")

        # 📤 Export Section
    st.subheader("📤 Export Data")

    if not filtered.empty:
        from io import BytesIO
        import pandas as pd

        # Prepare Excel in memory
        output = BytesIO()
        with pd.ExcelWriter(output, engine="openpyxl") as writer:
            # Write full device list to "Device List" sheet
            devices.to_excel(writer, index=False, sheet_name="Device List")

             # Write filtered commands to "Command List" sheet
            filtered.to_excel(writer, index=False, sheet_name="Command List")

        # Create a download button
        st.download_button(
            label="💾 Download Report as Excel",
            data=output.getvalue(),
            file_name=f"VRC_Report_{test_info.get('testId', 'unknown')}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )

        st.caption("📘 The exported Excel includes both **Device List** and **Command List** sheets.")
    else:
        st.info("Upload a report and apply filters to enable export.")
