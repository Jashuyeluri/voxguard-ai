import os
import hmac
import requests
import streamlit as st

st.set_page_config(page_title="VoxGuard AI", page_icon="🛡️", layout="wide")
st.title("🛡️ VoxGuard AI")
st.caption("Voice agent policy auditing • deterministic rules with optional evidence-checked AI suggestions")

dashboard_username = os.getenv("DASHBOARD_USERNAME", "")
dashboard_password = os.getenv("DASHBOARD_PASSWORD", "")
if dashboard_username and dashboard_password:
    if not st.session_state.get("dashboard_authenticated", False):
        with st.form("dashboard-login"):
            username_input = st.text_input("Username")
            password_input = st.text_input("Password", type="password")
            submitted = st.form_submit_button("Sign in")
        if submitted:
            user_ok = hmac.compare_digest(username_input, dashboard_username)
            pass_ok = hmac.compare_digest(password_input, dashboard_password)
            if user_ok and pass_ok:
                st.session_state["dashboard_authenticated"] = True
                st.rerun()
            st.error("Invalid username or password")
        st.stop()

api_url = st.sidebar.text_input("API URL", os.getenv("VOXGUARD_API_URL", "http://localhost:8000")).rstrip("/")
if "://" not in api_url:
    api_url = "http://" + api_url
api_key = os.getenv("VOXGUARD_API_KEY", "")
if not api_key:
    api_key = st.sidebar.text_input("API key", "", type="password")
elif dashboard_username and dashboard_password and st.sidebar.button("Sign out"):
    st.session_state["dashboard_authenticated"] = False
    st.rerun()
headers = {"X-API-Key": api_key} if api_key else {}


def api(method: str, path: str, **kwargs):
    try:
        response = requests.request(method, api_url + path, headers=headers, timeout=12, **kwargs)
        response.raise_for_status()
        return response.json()
    except requests.RequestException as exc:
        detail = "API request failed. Check that the backend is running and the API key is correct."
        if getattr(exc, "response", None) is not None and exc.response is not None:
            detail += f" (HTTP {exc.response.status_code})"
        st.error(detail)
        return None


page = st.sidebar.radio("Navigate", ["Overview", "Audits", "Submit / CSV", "Policy management"])
if page == "Overview":
    data = api("GET", "/analytics")
    if data:
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Audits", data["total"])
        c2.metric("Flagged", data["flagged"])
        c3.metric("Critical escalations", data["escalated"])
        c4.metric("Average safety score", data["average_safety_score"] if data["average_safety_score"] is not None else "—")
        left, right = st.columns(2)
        with left:
            st.subheader("Findings by severity")
            st.bar_chart(data["by_severity"] or {"No findings": 0})
        with right:
            st.subheader("Human review decisions")
            st.bar_chart({r["decision"]: r["count"] for r in data["reviews"]} or {"No reviews": 0})
        st.caption("Dashboard values are computed from persisted audit and review records.")
elif page == "Audits":
    status = st.selectbox("Status", ["All", "clear", "flagged", "reviewed"])
    result = api("GET", "/audits", params={"status": None if status == "All" else status, "limit": 250})
    if result:
        st.caption(f"{result['total']} matching audits")
        for audit in result["items"]:
            title = f"{audit['conversation_id']} · {audit['status']} · score {audit['safety_score']}"
            with st.expander(title):
                st.write("Agent:", audit["agent_id"], "| created:", audit["created_at"])
                st.write("Transcript SHA-256:", audit["transcript_sha256"])
                if audit["escalated"]:
                    st.error("Critical finding: escalated for human attention")
                for finding in audit["findings"]:
                    st.warning(f"{finding['severity'].upper()} · {finding['policy_name']}: “{finding['evidence']}” ({finding['source']})")
                if not audit["findings"]:
                    st.success("No policy findings")
                with st.form(f"review-{audit['id']}"):
                    reviewer = st.text_input("Reviewer", key=f"reviewer-{audit['id']}")
                    decision = st.selectbox("Decision", ["confirmed", "dismissed", "needs_follow_up"], key=f"decision-{audit['id']}")
                    note = st.text_input("Note", key=f"note-{audit['id']}")
                    if st.form_submit_button("Save review"):
                        review = api("POST", f"/audits/{audit['id']}/review", json={"reviewer": reviewer, "decision": decision, "note": note})
                        if review:
                            st.success("Review saved")
elif page == "Submit / CSV":
    st.subheader("Submit a conversation")
    with st.form("conversation"):
        conversation_id = st.text_input("Conversation ID")
        agent_id = st.text_input("Agent ID", "demo-agent")
        transcript = st.text_area("Transcript", height=180)
        submit = st.form_submit_button("Audit conversation")
    if submit:
        result = api("POST", "/conversations", json={"conversation_id": conversation_id, "agent_id": agent_id, "transcript": transcript})
        if result:
            st.success("New audit stored" if result["created"] else "Existing audit returned (idempotent)")
            st.json(result["audit"])
    st.divider()
    st.subheader("Upload CSV")
    st.caption("Required headers: conversation_id, transcript. Optional: agent_id. Maximum 5 MB / 1,000 rows by default.")
    file = st.file_uploader("Choose a UTF-8 CSV", type=["csv"])
    if file and st.button("Audit CSV"):
        result = api("POST", "/conversations/csv", files={"file": (file.name, file.getvalue(), "text/csv")})
        if result:
            st.success(f"Processed {result['count']} rows")
            st.json(result)
elif page == "Policy management":
    st.subheader("Current policy versions")
    policies = api("GET", "/policies")
    if policies:
        st.dataframe(policies, width="stretch", hide_index=True)
    st.subheader("Create a policy")
    st.caption("Patterns use Python regular expression syntax. Changes apply to future audits; prior audits retain their policy snapshot.")
    with st.form("policy"):
        name = st.text_input("Name")
        description = st.text_input("Description")
        pattern = st.text_input("Case-insensitive regex")
        severity = st.selectbox("Severity", ["low", "medium", "high", "critical"])
        enabled = st.checkbox("Enabled", True)
        if st.form_submit_button("Create policy"):
            created = api("POST", "/policies", json={"name": name, "description": description, "pattern": pattern, "severity": severity, "enabled": enabled})
            if created:
                st.success(f"Created policy version {created['version']}")
