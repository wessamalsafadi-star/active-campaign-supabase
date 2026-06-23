import streamlit as st
import requests

# ─── Config ───────────────────────────────────────────────────────────────────
st.set_page_config(page_title="ActiveCampaign Manager", page_icon="📋", layout="centered")

SUPABASE_URL = st.secrets.get("SUPABASE_URL", "https://lcakezpksltscljxszkq.supabase.co")
SERVICE_KEY  = st.secrets.get("SUPABASE_SERVICE_KEY", "")

HEADERS = {
    "apikey": SERVICE_KEY,
    "Authorization": f"Bearer {SERVICE_KEY}",
    "Content-Type": "application/json",
}

TABLE_URL = f"{SUPABASE_URL}/rest/v1/active_campaigns"


# ─── Supabase helpers ─────────────────────────────────────────────────────────
def fetch_campaigns():
    try:
        resp = requests.get(
            TABLE_URL,
            headers=HEADERS,
            params={"select": "*", "order": "created_at.desc"},
            timeout=10,
        )
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        st.error(f"Could not load campaigns: {e}")
        return []


def insert_campaign(name, templates):
    payload = {"name": name, "templates": templates}
    resp = requests.post(
        TABLE_URL,
        headers={**HEADERS, "Prefer": "return=representation"},
        json=payload,
        timeout=10,
    )
    resp.raise_for_status()
    return resp.json()


def update_campaign(campaign_id, name, templates):
    payload = {"name": name, "templates": templates}
    resp = requests.patch(
        TABLE_URL,
        headers={**HEADERS, "Prefer": "return=representation"},
        params={"id": f"eq.{campaign_id}"},
        json=payload,
        timeout=10,
    )
    resp.raise_for_status()
    return resp.json()


def delete_campaign(campaign_id):
    resp = requests.delete(
        TABLE_URL,
        headers=HEADERS,
        params={"id": f"eq.{campaign_id}"},
        timeout=10,
    )
    resp.raise_for_status()


# ─── UI ───────────────────────────────────────────────────────────────────────
st.title("📋 ActiveCampaign Manager")
st.caption("Map ActiveCampaign campaigns to their WhatsApp templates — feeds the dashboard's leads tracking.")

if not SERVICE_KEY:
    st.warning(
        "No Supabase service key configured. Add `SUPABASE_SERVICE_KEY` to your "
        "`.streamlit/secrets.toml` file before this app can read or write data."
    )
    st.code(
        'SUPABASE_URL = "https://lcakezpksltscljxszkq.supabase.co"\n'
        'SUPABASE_SERVICE_KEY = "your_service_role_key_here"',
        language="toml",
    )
    st.stop()

tab_add, tab_manage = st.tabs(["➕ Add campaign", "📂 Manage campaigns"])

# ── Add new campaign ──────────────────────────────────────────────────────────
with tab_add:
    st.subheader("Add a new campaign")

    if "template_count" not in st.session_state:
        st.session_state.template_count = 1

    campaign_name = st.text_input("Campaign name", placeholder="e.g. Landlords Reheat 11 Months")

    st.markdown("**Templates** (the exact template name used in the webhook `campaign` query param)")

    templates = []
    for i in range(st.session_state.template_count):
        col1, col2 = st.columns([5, 1])
        with col1:
            t = st.text_input(
                f"Template {i + 1}",
                key=f"template_{i}",
                placeholder="e.g. landlords_reheat_11_months_version_2",
                label_visibility="collapsed",
            )
            if t.strip():
                templates.append(t.strip())
        with col2:
            if i == st.session_state.template_count - 1:
                if st.button("➕", key=f"add_{i}", help="Add another template"):
                    st.session_state.template_count += 1
                    st.rerun()

    if st.session_state.template_count > 1:
        if st.button("➖ Remove last template field"):
            st.session_state.template_count -= 1
            st.rerun()

    st.divider()

    if st.button("✅ Save campaign", type="primary", use_container_width=True):
        if not campaign_name.strip():
            st.error("Campaign name is required.")
        elif not templates:
            st.error("Add at least one template.")
        else:
            try:
                insert_campaign(campaign_name.strip(), templates)
                st.success(f"Saved '{campaign_name}' with {len(templates)} template(s).")
                st.session_state.template_count = 1
                for i in range(10):
                    st.session_state.pop(f"template_{i}", None)
                st.rerun()
            except Exception as e:
                st.error(f"Failed to save: {e}")

# ── Manage existing campaigns ─────────────────────────────────────────────────
with tab_manage:
    st.subheader("Existing campaigns")

    if st.button("🔄 Refresh list"):
        st.rerun()

    campaigns = fetch_campaigns()

    if not campaigns:
        st.info("No campaigns added yet. Use the 'Add campaign' tab to create one.")
    else:
        search = st.text_input("Search campaigns", placeholder="Filter by name...")
        filtered = [
            c for c in campaigns
            if not search or search.lower() in c.get("name", "").lower()
        ]

        st.caption(f"{len(filtered)} of {len(campaigns)} campaigns")

        for c in filtered:
            with st.expander(f"**{c['name']}** — {len(c.get('templates', []))} template(s)"):
                edit_name = st.text_input("Name", value=c["name"], key=f"edit_name_{c['id']}")

                templates_str = "\n".join(c.get("templates", []))
                edit_templates_str = st.text_area(
                    "Templates (one per line)",
                    value=templates_str,
                    key=f"edit_templates_{c['id']}",
                    height=min(150, 40 + 24 * max(1, len(c.get("templates", [])))),
                )

                col1, col2 = st.columns(2)
                with col1:
                    if st.button("💾 Save changes", key=f"save_{c['id']}", use_container_width=True):
                        new_templates = [t.strip() for t in edit_templates_str.split("\n") if t.strip()]
                        if not edit_name.strip():
                            st.error("Name cannot be empty.")
                        elif not new_templates:
                            st.error("At least one template required.")
                        else:
                            try:
                                update_campaign(c["id"], edit_name.strip(), new_templates)
                                st.success("Updated.")
                                st.rerun()
                            except Exception as e:
                                st.error(f"Failed to update: {e}")
                with col2:
                    if st.button("🗑️ Delete", key=f"delete_{c['id']}", use_container_width=True):
                        try:
                            delete_campaign(c["id"])
                            st.success("Deleted.")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Failed to delete: {e}")

st.divider()
st.caption(
    "Templates entered here must exactly match the `campaign` query parameter sent by the "
    "ActiveCampaign webhook (e.g. the value of `query.campaign` in n8n), since that's how the "
    "dashboard matches leads from the `leads` table to a campaign."
)
