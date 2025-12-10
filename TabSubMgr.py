import streamlit as st
import tableauserverclient as TSC
import pandas as pd
from typing import List, Optional, Dict
from concurrent.futures import ThreadPoolExecutor, as_completed
import time

# --- Page Configuration ---
st.set_page_config(
    page_title="Tableau Subscription Manager",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# --- Custom CSS for Modern Look ---
st.markdown("""
<style>
    /* Main container styling */
    .main .block-container {
        padding-top: 2rem;
        padding-bottom: 2rem;
    }
    
    /* Card-like containers */
    .stAlert {
        border-radius: 8px;
        border-left: 4px solid;
    }
    
    /* Button styling */
    .stButton button {
        border-radius: 6px;
        font-weight: 500;
        transition: all 0.3s ease;
    }
    
    /* Metrics styling */
    [data-testid="stMetricValue"] {
        font-size: 2rem;
        font-weight: 600;
    }
    
    /* Dataframe styling */
    .stDataFrame {
        border-radius: 8px;
        overflow: hidden;
    }
    
    /* Sidebar styling */
    [data-testid="stSidebar"] {
        background-color: #f8f9fa;
    }
    
    /* Tab styling */
    .stTabs [data-baseweb="tab-list"] {
        gap: 2rem;
    }
    
    .stTabs [data-baseweb="tab"] {
        padding: 0.75rem 1.5rem;
        font-weight: 500;
    }
    
    /* Success message styling */
    .success-box {
        padding: 1rem;
        border-radius: 8px;
        background-color: #d4edda;
        border: 1px solid #c3e6cb;
        color: #155724;
        margin: 1rem 0;
    }
    
    /* Warning message styling */
    .warning-box {
        padding: 1rem;
        border-radius: 8px;
        background-color: #fff3cd;
        border: 1px solid #ffeaa7;
        color: #856404;
        margin: 1rem 0;
    }
</style>
""", unsafe_allow_html=True)

# --- Helper Functions with Optimized Caching ---

def get_connection_key(server_url: str, site_name: str) -> str:
    """Generate a stable cache key for connection-dependent data."""
    return f"{server_url}_{site_name or 'default'}"

@st.cache_data(ttl=600, show_spinner=False)
def get_schedules(server_url: str, site_name: str, _conn) -> List:
    """Fetches available subscription schedules from Tableau."""
    try:
        schedules = list(TSC.Pager(_conn.schedules))
        return [s for s in schedules if s.type == 'Subscription']
    except Exception as e:
        st.error(f"❌ Error fetching schedules: {e}")
        return []

@st.cache_data(ttl=600, show_spinner=False)
def get_users(server_url: str, site_name: str, _conn) -> List:
    """Fetches all users from the site."""
    try:
        users = list(TSC.Pager(_conn.users))
        return users
    except Exception as e:
        st.error(f"❌ Error fetching users: {e}")
        return []

@st.cache_data(ttl=600, show_spinner=False)
def get_workbooks(server_url: str, site_name: str, _conn) -> List:
    """Fetches workbooks with pagination support."""
    try:
        req_option = TSC.RequestOptions()
        req_option.page_size = 100  # Optimize page size
        workbooks = list(TSC.Pager(_conn.workbooks, req_option))
        return workbooks
    except Exception as e:
        st.error(f"❌ Error fetching workbooks: {e}")
        return []

@st.cache_data(ttl=300, show_spinner=False)
def get_views_for_workbook(server_url: str, site_name: str, workbook_id: str, _conn) -> List:
    """Fetches views for a specific workbook with caching."""
    try:
        wb = _conn.workbooks.get_by_id(workbook_id)
        _conn.workbooks.populate_views(wb)
        return wb.views
    except Exception as e:
        st.error(f"❌ Error fetching views: {e}")
        return []

@st.cache_data(ttl=60, show_spinner=False)
def get_current_subscriptions(server_url: str, site_name: str, _conn) -> pd.DataFrame:
    """Fetches all existing subscriptions with optimized data structure."""
    try:
        subs = list(TSC.Pager(_conn.subscriptions))
        data = []
        for sub in subs:
            user_name = sub.user.name if sub.user else "Unknown"
            view_name = sub.content.name if sub.content else "Unknown"
            sched_name = sub.schedule.name if sub.schedule else "Unknown"
            
            data.append({
                "id": sub.id,
                "User": user_name,
                "Subject": sub.subject,
                "View": view_name,
                "Schedule": sched_name
            })
        return pd.DataFrame(data)
    except Exception as e:
        st.error(f"❌ Error fetching subscriptions: {e}")
        return pd.DataFrame()

def create_subscription_batch(server, subscription_configs: List[Dict]) -> tuple:
    """Create multiple subscriptions with better error handling."""
    success_count = 0
    errors = []
    
    for config in subscription_configs:
        try:
            new_sub = TSC.SubscriptionItem(
                subject=config['subject'],
                schedule_id=config['schedule_id'],
                user_id=config['user_id'],
                target_item=config['target_item']
            )
            server.subscriptions.create(new_sub)
            success_count += 1
        except Exception as e:
            error_msg = f"{config['user_name']} → {config['view_name']}: {str(e)}"
            errors.append(error_msg)
    
    return success_count, errors

# --- Main Application Logic ---

def render_connection_sidebar():
    """Render the connection sidebar with validation."""
    with st.sidebar:
        st.markdown("### 🔐 Connection")
        
        server_url = st.text_input(
            "Server URL",
            placeholder="https://prod-useast-b.online.tableau.com",
            help="Your Tableau Server or Cloud URL"
        )
        
        site_name = st.text_input(
            "Site Name",
            placeholder="site-name",
            help="Leave blank for Default site"
        )
        
        st.markdown("---")
        
        auth_mode = st.radio(
            "Authentication",
            ["Personal Access Token", "Username/Password"],
            help="PAT recommended for security"
        )
        
        # Auth inputs based on mode
        if auth_mode == "Personal Access Token":
            token_name = st.text_input("Token Name", key="token_name")
            token_value = st.text_input("Token Secret", type="password", key="token_value")
            can_connect = bool(server_url and token_name and token_value)
        else:
            username = st.text_input("Username", key="username")
            password = st.text_input("Password", type="password", key="password")
            can_connect = bool(server_url and username and password)

        st.markdown("---")
        
        # Connection status
        if 'tableau_conn' in st.session_state:
            st.success("✅ Connected")
            if st.button("🔌 Disconnect", type="secondary", use_container_width=True):
                try:
                    st.session_state['tableau_conn'].auth.sign_out()
                except:
                    pass
                for key in ['tableau_conn', 'server_url', 'site_name']:
                    if key in st.session_state:
                        del st.session_state[key]
                st.rerun()
        else:
            connect_btn = st.button(
                "🔗 Connect",
                type="primary",
                disabled=not can_connect,
                use_container_width=True
            )

            if connect_btn:
                with st.spinner("Connecting..."):
                    try:
                        if auth_mode == "Personal Access Token":
                            auth = TSC.PersonalAccessTokenAuth(
                                token_name, token_value, site_id=site_name
                            )
                        else:
                            auth = TSC.TableauAuth(
                                username, password, site_id=site_name
                            )

                        server = TSC.Server(server_url, use_server_version=True)
                        server.auth.sign_in(auth)
                        
                        # Store in session state
                        st.session_state['tableau_conn'] = server
                        st.session_state['server_url'] = server_url
                        st.session_state['site_name'] = site_name or 'default'
                        
                        st.rerun()
                        
                    except Exception as e:
                        st.error(f"❌ Connection failed: {str(e)}")

def render_bulk_create_tab(server, server_url, site_name):
    """Render the bulk subscription creation interface."""
    st.markdown("### ➕ Create New Subscriptions")
    st.markdown("Select schedule, content, and users to create bulk subscriptions.")
    
    # Create a clean 2-column layout
    col1, col2 = st.columns(2, gap="large")

    with col1:
        st.markdown("#### 📅 Schedule & Content")
        
        # 1. Schedule Selection
        schedules = get_schedules(server_url, site_name, server)
        if not schedules:
            st.warning("⚠️ No subscription schedules found.")
            return
            
        sched_map = {f"{s.name} ({s.frequency})" if hasattr(s, 'frequency') else s.name: s 
                     for s in schedules}
        selected_sched_name = st.selectbox(
            "Select Schedule",
            options=list(sched_map.keys()),
            help="Choose when subscriptions should be delivered"
        )
        selected_sched = sched_map.get(selected_sched_name)

        # 2. Workbook Selection
        with st.spinner("Loading workbooks..."):
            workbooks = get_workbooks(server_url, site_name, server)
        
        if not workbooks:
            st.warning("⚠️ No workbooks found.")
            return
            
        # Add search functionality for workbooks
        wb_search = st.text_input("🔍 Filter workbooks", placeholder="Type to search...")
        
        filtered_wbs = [wb for wb in workbooks 
                       if wb_search.lower() in wb.name.lower()] if wb_search else workbooks
        
        if not filtered_wbs:
            st.info("No workbooks match your search.")
            return
            
        wb_map = {wb.name: wb for wb in filtered_wbs}
        selected_wb_name = st.selectbox(
            "Select Workbook",
            options=list(wb_map.keys()),
            help="Choose the workbook containing your views"
        )

        # 3. View Selection
        selected_views = []
        if selected_wb_name:
            target_wb = wb_map[selected_wb_name]
            with st.spinner("Loading views..."):
                views = get_views_for_workbook(server_url, site_name, target_wb.id, server)
            
            if views:
                view_map = {v.name: v for v in views}
                selected_view_names = st.multiselect(
                    "Select Views",
                    options=list(view_map.keys()),
                    help="Choose one or more views to subscribe to"
                )
                selected_views = [view_map[n] for n in selected_view_names]
            else:
                st.info("No views found in this workbook.")

    with col2:
        st.markdown("#### 👥 Recipients & Details")
        
        # 4. User Selection
        with st.spinner("Loading users..."):
            users = get_users(server_url, site_name, server)
        
        if not users:
            st.warning("⚠️ No users found.")
            return
        
        # Add search functionality for users
        user_search = st.text_input("🔍 Filter users", placeholder="Type to search...")
        
        filtered_users = [u for u in users 
                         if user_search.lower() in u.name.lower()] if user_search else users
        
        user_map = {u.name: u for u in filtered_users}
        selected_user_names = st.multiselect(
            "Select Users",
            options=list(user_map.keys()),
            help="Choose recipients for the subscriptions"
        )
        selected_users = [user_map[n] for n in selected_user_names]

        # 5. Subject Line
        sub_subject = st.text_input(
            "Email Subject",
            value="Tableau Report Subscription",
            help="Subject line for subscription emails"
        )
        
        # Summary metrics
        if selected_views and selected_users:
            st.markdown("---")
            st.markdown("#### 📊 Summary")
            metric_col1, metric_col2, metric_col3 = st.columns(3)
            with metric_col1:
                st.metric("Views", len(selected_views))
            with metric_col2:
                st.metric("Users", len(selected_users))
            with metric_col3:
                st.metric("Total", len(selected_views) * len(selected_users))

    st.markdown("---")

    # Create button with validation
    can_create = bool(selected_sched and selected_views and selected_users and sub_subject)
    
    if st.button(
        "🚀 Create Subscriptions",
        type="primary",
        disabled=not can_create,
        use_container_width=True
    ):
        # Build subscription configurations
        subscription_configs = []
        for view in selected_views:
            for user in selected_users:
                subscription_configs.append({
                    'subject': sub_subject,
                    'schedule_id': selected_sched.id,
                    'user_id': user.id,
                    'target_item': view,
                    'user_name': user.name,
                    'view_name': view.name
                })
        
        # Progress tracking
        total_ops = len(subscription_configs)
        progress_bar = st.progress(0, text="Starting...")
        status_container = st.empty()
        
        # Process subscriptions
        success_count, errors = create_subscription_batch(server, subscription_configs)
        
        # Update progress
        progress_bar.progress(1.0, text="Complete!")
        time.sleep(0.5)
        progress_bar.empty()
        
        # Show results
        if success_count > 0:
            st.success(f"✅ Successfully created {success_count} of {total_ops} subscriptions!")
        
        if errors:
            with st.expander(f"⚠️ View {len(errors)} Errors", expanded=True):
                for error in errors:
                    st.error(error, icon="❌")
        
        # Clear cache for subscriptions
        get_current_subscriptions.clear()

def render_audit_delete_tab(server, server_url, site_name):
    """Render the subscription management interface."""
    st.markdown("### 🗂️ Manage Subscriptions")
    
    # Action buttons
    col1, col2, col3 = st.columns([1, 1, 3])
    with col1:
        if st.button("🔄 Refresh", use_container_width=True):
            get_current_subscriptions.clear()
            st.rerun()
    
    # Fetch subscriptions
    with st.spinner("Loading subscriptions..."):
        df_subs = get_current_subscriptions(server_url, site_name, server)

    if df_subs.empty:
        st.info("📭 No subscriptions found on this site.")
        return

    # Display metrics
    st.markdown("---")
    metric_col1, metric_col2, metric_col3, metric_col4 = st.columns(4)
    with metric_col1:
        st.metric("Total Subscriptions", len(df_subs))
    with metric_col2:
        st.metric("Unique Users", df_subs['User'].nunique())
    with metric_col3:
        st.metric("Unique Views", df_subs['View'].nunique())
    with metric_col4:
        st.metric("Schedules", df_subs['Schedule'].nunique())

    st.markdown("---")

    # Search and filter
    search_term = st.text_input("🔍 Search subscriptions", placeholder="Filter by user, view, or subject...")
    
    if search_term:
        mask = (
            df_subs['User'].str.contains(search_term, case=False, na=False) |
            df_subs['View'].str.contains(search_term, case=False, na=False) |
            df_subs['Subject'].str.contains(search_term, case=False, na=False)
        )
        df_filtered = df_subs[mask]
    else:
        df_filtered = df_subs

    st.markdown(f"**Showing {len(df_filtered)} subscriptions**")

    # Data editor for selection
    df_display = df_filtered.copy()
    df_display.insert(0, "Select", False)
    
    edited_df = st.data_editor(
        df_display,
        hide_index=True,
        use_container_width=True,
        column_config={
            "Select": st.column_config.CheckboxColumn(
                "Select",
                help="Select subscriptions to delete",
                default=False
            ),
            "id": None  # Hide ID column
        },
        disabled=["User", "Subject", "View", "Schedule"],
        key="sub_editor"
    )

    # Deletion logic
    rows_to_delete = edited_df[edited_df["Select"] == True]

    if not rows_to_delete.empty:
        st.markdown("---")
        st.warning(f"⚠️ You have selected **{len(rows_to_delete)}** subscriptions for deletion.")
        
        col1, col2 = st.columns([1, 4])
        with col1:
            if st.button("🗑️ Delete Selected", type="primary", use_container_width=True):
                progress_bar = st.progress(0, text="Deleting...")
                del_count = 0
                errors = []
                
                for index, row in rows_to_delete.iterrows():
                    sub_id = row["id"]
                    try:
                        server.subscriptions.delete(sub_id)
                        del_count += 1
                    except Exception as e:
                        errors.append(f"Failed to delete subscription {sub_id}: {str(e)}")
                    
                    progress_bar.progress(del_count / len(rows_to_delete))

                progress_bar.empty()
                
                if del_count > 0:
                    st.success(f"✅ Successfully deleted {del_count} subscriptions!")
                
                if errors:
                    with st.expander("⚠️ View Errors"):
                        for error in errors:
                            st.error(error)
                
                # Clear cache and refresh
                get_current_subscriptions.clear()
                time.sleep(1)
                st.rerun()

def main():
    """Main application entry point."""
    
    # Header
    st.markdown("""
        <h1 style='text-align: center; margin-bottom: 0;'>📊 Tableau Subscription Manager</h1>
        <p style='text-align: center; color: #666; margin-top: 0.5rem;'>
            Bulk manage subscriptions for Tableau Cloud and Server
        </p>
    """, unsafe_allow_html=True)
    
    st.markdown("---")

    # Render sidebar
    render_connection_sidebar()

    # Main content area
    if 'tableau_conn' in st.session_state:
        server = st.session_state['tableau_conn']
        server_url = st.session_state.get('server_url', '')
        site_name = st.session_state.get('site_name', 'default')
        
        # Tabs
        tab1, tab2 = st.tabs(["➕ Create Subscriptions", "🗂️ Manage Subscriptions"])

        with tab1:
            render_bulk_create_tab(server, server_url, site_name)

        with tab2:
            render_audit_delete_tab(server, server_url, site_name)

    else:
        # Welcome screen
        st.markdown("""
            <div style='text-align: center; padding: 3rem; background-color: #f8f9fa; border-radius: 10px; margin: 2rem 0;'>
                <h3>👋 Welcome!</h3>
                <p>Connect to your Tableau Server or Cloud instance using the sidebar to get started.</p>
                <p style='color: #666; margin-top: 1rem;'>
                    💡 <strong>Tip:</strong> Use Personal Access Tokens for enhanced security
                </p>
            </div>
        """, unsafe_allow_html=True)

if __name__ == "__main__":
    main()