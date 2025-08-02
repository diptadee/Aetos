"""
Aetos Fleet Management Dashboard - Streamlit Application
"""

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import folium
from streamlit_folium import st_folium
import redis
import json
from datetime import datetime, timedelta
import time
import sys
import os

# Add src to path for imports
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from config.config import settings
from src.services.redis_broker import RedisBroker
from dashboard.llm_chat_interface import add_chat_to_dashboard


# Page configuration
st.set_page_config(
    page_title="Aetos Fleet Management",
    page_icon="🚚",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        font-weight: bold;
        color: #1f77b4;
        text-align: center;
        margin-bottom: 2rem;
    }
    .metric-card {
        background-color: #f0f8ff;
        padding: 1rem;
        border-radius: 0.5rem;
        border-left: 4px solid #1f77b4;
    }
    .status-active { color: #28a745; }
    .status-idle { color: #ffc107; }
    .status-delayed { color: #dc3545; }
</style>
""", unsafe_allow_html=True)


class AetosDashboard:
    def __init__(self):
        self.redis_broker = RedisBroker(
            host=settings.redis_host,
            port=settings.redis_port,
            db=settings.redis_db
        )
        
        if 'vehicle_data' not in st.session_state:
            st.session_state.vehicle_data = {}
        
        if 'traffic_incidents' not in st.session_state:
            st.session_state.traffic_incidents = []
    
    def load_vehicle_data(self):
        """Load vehicle data from Redis"""
        try:
            redis_client = self.redis_broker.get_client()
            if redis_client:
                # Get all vehicle data from Redis
                vehicle_keys = redis_client.keys("vehicle:*")
                current_vehicle_data = {}
                
                for key in vehicle_keys:
                    try:
                        vehicle_data = redis_client.get(key)
                        if vehicle_data:
                            vehicle_info = json.loads(vehicle_data)
                            vehicle_id = key.split(':')[1] if ':' in key else key
                            current_vehicle_data[vehicle_id] = vehicle_info
                    except Exception as e:
                        st.warning(f"Error loading vehicle {key}: {e}")
                
                st.session_state.vehicle_data = current_vehicle_data
                
                # Also load traffic incidents
                self.load_traffic_incidents(redis_client)
                
        except Exception as e:
            st.error(f"Failed to connect to Redis: {e}")
    
    def load_traffic_incidents(self, redis_client):
        """Load traffic incidents from Redis"""
        try:
            incident_keys = redis_client.keys("incident:*")
            simulated_keys = redis_client.keys("simulated_incident:*")
            all_incident_keys = incident_keys + simulated_keys
            
            incidents = []
            for key in all_incident_keys:
                try:
                    incident_data = redis_client.get(key)
                    if incident_data:
                        incident_info = json.loads(incident_data)
                        incidents.append(incident_info)
                except Exception as e:
                    st.warning(f"Error loading incident {key}: {e}")
            
            st.session_state.traffic_incidents = incidents
            
        except Exception as e:
            st.warning(f"Failed to load traffic incidents: {e}")
    
    def render_header(self):
        """Render dashboard header"""
        st.markdown('<h1 class="main-header">🚚 Aetos Fleet Management Dashboard</h1>', 
                   unsafe_allow_html=True)
        st.markdown("**Mumbai Metropolitan Region - Real-time Fleet Monitoring**")
        st.markdown("---")
    
    def render_metrics(self):
        """Render key metrics"""
        col1, col2, col3, col4 = st.columns(4)
        
        total_vehicles = len(st.session_state.vehicle_data)
        active_vehicles = sum(1 for v in st.session_state.vehicle_data.values() 
                            if v.get('status') == 'en_route')
        idle_vehicles = sum(1 for v in st.session_state.vehicle_data.values() 
                          if v.get('status') == 'idle')
        incidents = len(st.session_state.traffic_incidents)
        
        with col1:
            st.metric("Total Vehicles", total_vehicles, help="Total vehicles in fleet")
        
        with col2:
            st.metric("Active Routes", active_vehicles, help="Vehicles currently en route")
        
        with col3:
            st.metric("Idle Vehicles", idle_vehicles, help="Vehicles waiting for assignment")
        
        with col4:
            st.metric("Traffic Incidents", incidents, help="Active traffic incidents detected")
    
    def render_fleet_map(self):
        """Render the main fleet map"""
        st.subheader("🗺️ Live Fleet Map")
        
        if not st.session_state.vehicle_data and not st.session_state.traffic_incidents:
            st.info("No vehicle or incident data available. Start the system to see live data.")
            return None
        
        # Create Mumbai map
        mumbai_center = [19.0760, 72.8777]
        m = folium.Map(location=mumbai_center, zoom_start=11)
        
        # Add vehicle markers
        vehicle_count = 0
        for vehicle_id, vehicle_data in st.session_state.vehicle_data.items():
            if 'current_position' in vehicle_data and vehicle_data['current_position']:
                try:
                    lat, lon = vehicle_data['current_position']
                    status = vehicle_data.get('status', 'unknown')
                    speed = vehicle_data.get('speed_kmh', 0)
                    
                    # Color based on status
                    color_map = {
                        'en_route': 'green',
                        'idle': 'orange',
                        'delayed': 'red',
                        'arrived': 'blue',
                        'rerouting': 'purple'
                    }
                    color = color_map.get(status, 'gray')
                    
                    # Create detailed popup
                    popup_html = f"""
                    <div style='width: 200px'>
                        <h4>Vehicle {vehicle_id}</h4>
                        <p><b>Status:</b> {status.title()}</p>
                        <p><b>Speed:</b> {speed:.1f} km/h</p>
                        <p><b>Position:</b> {lat:.4f}, {lon:.4f}</p>
                        <p><b>Last Update:</b> {vehicle_data.get('last_update', 'Unknown')}</p>
                    </div>
                    """
                    
                    folium.Marker(
                        [lat, lon],
                        popup=folium.Popup(popup_html, max_width=250),
                        icon=folium.Icon(color=color, icon='truck', prefix='fa')
                    ).add_to(m)
                    
                    # Add route line if available
                    if vehicle_data.get('route') and len(vehicle_data['route']) > 1:
                        route_coordinates = []
                        for point in vehicle_data['route']:
                            if len(point) >= 2:
                                route_coordinates.append([point[0], point[1]])
                        
                        if len(route_coordinates) > 1:
                            folium.PolyLine(
                                route_coordinates,
                                color=color,
                                weight=3,
                                opacity=0.7,
                                popup=f"Route for {vehicle_id}"
                            ).add_to(m)
                    
                    vehicle_count += 1
                    
                except Exception as e:
                    st.warning(f"Error plotting vehicle {vehicle_id}: {e}")
        
        # Add traffic incidents
        incident_count = 0
        for incident in st.session_state.traffic_incidents:
            if 'location' in incident and incident['location']:
                try:
                    lat, lon = incident['location']
                    severity = incident.get('severity', 'unknown')
                    incident_type = incident.get('type', 'unknown')
                    
                    # Color based on severity
                    severity_colors = {
                        'low': 'yellow',
                        'medium': 'orange',
                        'high': 'red',
                        'severe': 'darkred'
                    }
                    color = severity_colors.get(severity.lower(), 'red')
                    
                    popup_html = f"""
                    <div style='width: 200px'>
                        <h4>Traffic Incident</h4>
                        <p><b>Type:</b> {incident_type.title()}</p>
                        <p><b>Severity:</b> {severity.title()}</p>
                        <p><b>Description:</b> {incident.get('description', 'No details')}</p>
                        <p><b>Estimated Delay:</b> {incident.get('estimated_delay_minutes', 0)} min</p>
                    </div>
                    """
                    
                    folium.Marker(
                        [lat, lon],
                        popup=folium.Popup(popup_html, max_width=250),
                        icon=folium.Icon(color=color, icon='exclamation-triangle', prefix='fa')
                    ).add_to(m)
                    
                    incident_count += 1
                    
                except Exception as e:
                    st.warning(f"Error plotting incident: {e}")
        
        # Display map info
        col1, col2 = st.columns(2)
        with col1:
            st.info(f"📍 {vehicle_count} vehicles plotted on map")
        with col2:
            st.info(f"⚠️ {incident_count} incidents plotted on map")
        
        # Display map
        map_data = st_folium(m, width=700, height=500, returned_objects=["last_object_clicked"])
        
        return map_data
    
    def render_vehicle_table(self):
        """Render vehicle status table"""
        st.subheader("📊 Vehicle Status")
        
        if not st.session_state.vehicle_data:
            st.info("No vehicle data available. Start the vehicle simulator to see data.")
            return
        
        # Prepare data for table
        table_data = []
        for vehicle_id, data in st.session_state.vehicle_data.items():
            try:
                # Format position
                current_pos = data.get('current_position', [0, 0])
                if isinstance(current_pos, list) and len(current_pos) >= 2:
                    location_str = f"{current_pos[0]:.4f}, {current_pos[1]:.4f}"
                else:
                    location_str = "N/A"
                
                # Format last update time
                last_update = data.get('last_update', 'Never')
                if last_update != 'Never':
                    try:
                        update_time = datetime.fromisoformat(last_update.replace('Z', '+00:00'))
                        last_update = update_time.strftime('%H:%M:%S')
                    except:
                        pass
                
                # Format ETA
                eta = data.get('estimated_arrival', 'N/A')
                if eta != 'N/A':
                    try:
                        eta_time = datetime.fromisoformat(eta.replace('Z', '+00:00'))
                        eta = eta_time.strftime('%H:%M')
                    except:
                        pass
                
                # Calculate progress if route available
                progress = "N/A"
                if data.get('route') and data.get('current_route_index') is not None:
                    total_points = len(data['route'])
                    current_index = data.get('current_route_index', 0)
                    if total_points > 0:
                        progress = f"{int((current_index / total_points) * 100)}%"
                
                table_data.append({
                    'Vehicle ID': vehicle_id,
                    'Status': data.get('status', 'Unknown').title(),
                    'Location': location_str,
                    'Speed (km/h)': f"{data.get('speed_kmh', 0):.1f}",
                    'Progress': progress,
                    'Distance (km)': f"{data.get('distance_traveled_km', 0):.1f}",
                    'Delay (min)': f"{data.get('traffic_delay_minutes', 0):.0f}",
                    'Last Update': last_update,
                    'ETA': eta
                })
            except Exception as e:
                st.warning(f"Error processing vehicle {vehicle_id}: {e}")
        
        if table_data:
            df = pd.DataFrame(table_data)
            
            # Color code status
            def color_status(status):
                colors = {
                    'En_Route': '🟢',
                    'Idle': '🟡', 
                    'Delayed': '🔴',
                    'Arrived': '🔵',
                    'Rerouting': '🟣'
                }
                return colors.get(status, '⚪') + ' ' + status
            
            df['Status'] = df['Status'].apply(color_status)
            
            # Display table with sorting
            st.dataframe(
                df,
                use_container_width=True,
                hide_index=True,
                column_config={
                    "Vehicle ID": st.column_config.TextColumn("Vehicle ID", width="small"),
                    "Status": st.column_config.TextColumn("Status", width="medium"),
                    "Location": st.column_config.TextColumn("Location", width="large"),
                    "Speed (km/h)": st.column_config.NumberColumn("Speed", format="%.1f"),
                    "Progress": st.column_config.TextColumn("Progress", width="small"),
                    "Distance (km)": st.column_config.NumberColumn("Distance", format="%.1f"),
                    "Delay (min)": st.column_config.NumberColumn("Delay", format="%.0f"),
                    "Last Update": st.column_config.TextColumn("Last Update", width="medium"),
                    "ETA": st.column_config.TextColumn("ETA", width="small")
                }
            )
        else:
            st.warning("No valid vehicle data to display")
    
    def render_charts(self):
        """Render performance charts"""
        col1, col2 = st.columns(2)
        
        with col1:
            st.subheader("📈 Fleet Status Distribution")
            if st.session_state.vehicle_data:
                status_counts = {}
                for vehicle_data in st.session_state.vehicle_data.values():
                    status = vehicle_data.get('status', 'unknown')
                    status_counts[status] = status_counts.get(status, 0) + 1
                
                fig = px.pie(
                    values=list(status_counts.values()),
                    names=list(status_counts.keys()),
                    title="Vehicle Status Distribution"
                )
                st.plotly_chart(fig, use_container_width=True)
            else:
                st.info("No data available for chart")
        
        with col2:
            st.subheader("⏱️ Response Times")
            # Placeholder for response time chart
            sample_data = pd.DataFrame({
                'Time': pd.date_range('2025-08-01', periods=24, freq='H'),
                'Avg Response Time (min)': [5, 7, 6, 8, 12, 15, 18, 20, 16, 14, 12, 10, 8, 9, 11, 13, 16, 18, 15, 12, 9, 7, 6, 5]
            })
            
            fig = px.line(
                sample_data,
                x='Time',
                y='Avg Response Time (min)',
                title="Average Response Time (24h)"
            )
            st.plotly_chart(fig, use_container_width=True)
    
    def render_sidebar(self):
        """Render sidebar controls"""
        st.sidebar.header("🎛️ Control Panel")
        
        # Auto-refresh toggle
        auto_refresh = st.sidebar.checkbox("Auto Refresh", value=True)
        refresh_interval = st.sidebar.slider("Refresh Interval (seconds)", 5, 60, 10)
        
        if auto_refresh:
            time.sleep(refresh_interval)
            st.rerun()
        
        # Manual refresh button
        if st.sidebar.button("🔄 Refresh Now"):
            st.rerun()
        
        st.sidebar.markdown("---")
        
        # System status
        st.sidebar.subheader("🔧 System Status")
        redis_status = "🟢 Connected" if self.redis_broker.connection_healthy else "🔴 Disconnected"
        st.sidebar.markdown(f"Redis: {redis_status}")
        
        # Fleet summary
        st.sidebar.subheader("📊 Fleet Summary")
        if st.session_state.vehicle_data:
            total = len(st.session_state.vehicle_data)
            active = sum(1 for v in st.session_state.vehicle_data.values() if v.get('status') == 'en_route')
            st.sidebar.metric("Total Vehicles", total)
            st.sidebar.metric("Active", active)
            st.sidebar.metric("Utilization", f"{(active/total*100):.0f}%" if total > 0 else "0%")
        else:
            st.sidebar.info("No vehicle data")
        
        # Traffic incidents summary
        if st.session_state.traffic_incidents:
            st.sidebar.subheader("⚠️ Active Incidents")
            high_severity = sum(1 for i in st.session_state.traffic_incidents 
                              if i.get('severity', '').lower() in ['high', 'severe'])
            st.sidebar.metric("Total Incidents", len(st.session_state.traffic_incidents))
            st.sidebar.metric("High Severity", high_severity)
        
        # Recent activity
        st.sidebar.subheader("📝 System Info")
        st.sidebar.info(f"Dashboard refreshed at {datetime.now().strftime('%H:%M:%S')}")
        
        if st.session_state.vehicle_data:
            last_update_times = []
            for vehicle_data in st.session_state.vehicle_data.values():
                last_update = vehicle_data.get('last_update')
                if last_update:
                    try:
                        update_time = datetime.fromisoformat(last_update.replace('Z', '+00:00'))
                        last_update_times.append(update_time)
                    except:
                        pass
            
            if last_update_times:
                latest_update = max(last_update_times)
                st.sidebar.info(f"Latest vehicle update: {latest_update.strftime('%H:%M:%S')}")
        
        # Debug info (collapsible)
        with st.sidebar.expander("🔍 Debug Info"):
            st.write("Session State Keys:", list(st.session_state.keys())[:5])
            if st.session_state.vehicle_data:
                st.write("Vehicle IDs:", list(st.session_state.vehicle_data.keys()))
            if st.session_state.traffic_incidents:
                st.write("Incident Count:", len(st.session_state.traffic_incidents))
    
    def run(self):
        """Main dashboard application"""
        self.render_header()
        self.render_sidebar()
        
        # Load data
        self.load_vehicle_data()
        
        # Render main content
        self.render_metrics()
        st.markdown("---")
        
        # Two-column layout for map and table
        col1, col2 = st.columns([2, 1])
        
        with col1:
            self.render_fleet_map()
        
        with col2:
            self.render_vehicle_table()
        
        st.markdown("---")
        self.render_charts()
        
        # Add LLM-powered chat interface
        st.markdown("---")
        fleet_status = self.load_current_fleet_status()
        add_chat_to_dashboard(self, fleet_status)
    
    def load_current_fleet_status(self) -> Dict:
        """Load current fleet status for LLM context"""
        try:
            return {
                'vehicles': st.session_state.vehicle_data,
                'summary': {
                    'total_vehicles': len(st.session_state.vehicle_data),
                    'active_vehicles': sum(1 for v in st.session_state.vehicle_data.values() if v.get('status') == 'en_route'),
                    'idle_vehicles': sum(1 for v in st.session_state.vehicle_data.values() if v.get('status') == 'idle'),
                    'delayed_vehicles': sum(1 for v in st.session_state.vehicle_data.values() if v.get('status') == 'delayed')
                },
                'incidents': st.session_state.traffic_incidents,
                'last_updated': datetime.now().isoformat()
            }
        except Exception as e:
            return {'error': str(e)}


if __name__ == "__main__":
    dashboard = AetosDashboard()
    dashboard.run()