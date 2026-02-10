import pkgutil
import importlib.util
import dash
from dash import html, dcc, Input, Output
import dash_bootstrap_components as dbc
import plotly.graph_objects as go
import numpy as np
import datetime

# --- PATCH: Fix for Python 3.14 'pkgutil' error ---
if not hasattr(pkgutil, 'find_loader'):
    def find_loader(fullname):
        spec = importlib.util.find_spec(fullname)
        return spec.loader if spec else None
    pkgutil.find_loader = find_loader
# --------------------------------------------------

# Initialize app with the CYBORG theme (Dark Mode)
app = dash.Dash(__name__, external_stylesheets=[dbc.themes.CYBORG])
server = app.server

# --- Global State ---
mission_state = {
    't_start': None,
    'running': False,
    'time_elapsed': [],
    'altitude': [],
    'velocity': [],
    'lat': 52.6638, # Ireland (approx Shannon/Limerick)
    'lon': -8.6267,
    'apogee_target': 9000,
    'battery': 100
}

# --- Custom Styling ---
# We use inline CSS here for simplicity, but in a real app, this goes in assets/style.css
CARD_STYLE = {
    "backgroundColor": "rgba(0, 0, 0, 0.3)",
    "border": "1px solid rgba(255, 255, 255, 0.2)",
    "borderRadius": "10px",
    "padding": "20px",
    "marginBottom": "20px",
    "boxShadow": "0 4px 8px 0 rgba(0, 0, 0, 0.5)"
}

# --- Helper Functions ---

def generate_map(lat, lon):
    fig = go.Figure(go.Scattermapbox(
        lat=[lat], lon=[lon],
        mode='markers',
        marker=go.scattermapbox.Marker(size=20, color='#00ffcc', symbol='rocket'),
        text=['Rocket Pos'],
    ))
    fig.update_layout(
        mapbox_style="carto-darkmatter",
        mapbox_zoom=10,
        mapbox_center={"lat": lat, "lon": lon},
        margin={"r":0,"t":0,"l":0,"b":0},
        paper_bgcolor='rgba(0,0,0,0)',
        height=450
    )
    return fig

def generate_velocity_chart(times, vels):
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=times, y=vels,
        mode='lines',
        line=dict(color='#00ffcc', width=2),
        fill='tozeroy',
        fillcolor='rgba(0, 255, 204, 0.1)'
    ))
    fig.update_layout(
        title={'text': "Velocity Telemetry", 'font': {'size': 14, 'color': '#aaa'}},
        xaxis=dict(showgrid=False, zeroline=False, title="Time (s)"),
        yaxis=dict(showgrid=True, gridcolor='rgba(255,255,255,0.1)', title="m/s"),
        margin={'l': 40, 'b': 40, 't': 40, 'r': 10},
        template="plotly_dark",
        height=250,
        paper_bgcolor='rgba(0,0,0,0)',
        plot_bgcolor='rgba(0,0,0,0)',
    )
    return fig

# --- Layout ---
app.layout = dbc.Container([
    dcc.Interval(id='interval', interval=1000, n_intervals=0),
    
    # Header
    dbc.Row([
        dbc.Col(html.H2("🚀 GROUND STATION ALPHA", className="text-center mb-4", style={'letterSpacing': '5px', 'opacity': '0.8'}))
    ]),

    dbc.Row([
        # --- LEFT PANEL: GPS & STATUS ---
        dbc.Col([
            html.Div([
                html.H4("GPS TRACKING", className="mb-3", style={'color': '#00ffcc'}),
                dcc.Graph(id='gps-map', config={'displayModeBar': False}),
                
                dbc.Row([
                    dbc.Col(html.H5(id='lat-val', className="mt-2", style={'fontFamily': 'monospace'}), width=6),
                    dbc.Col(html.H5(id='lon-val', className="mt-2", style={'fontFamily': 'monospace'}), width=6),
                ]),
                
                html.Hr(style={'borderColor': '#555'}),
                
                html.H5("MISSION PHASE", className="mb-3", style={'color': '#aaa'}),
                html.Div(id='phase-display')
                
            ], style=CARD_STYLE)
        ], width=12, lg=6),

        # --- RIGHT PANEL: DATA & GRAPHS ---
        dbc.Col([
            # Big Data Display
            html.Div([
                dbc.Row([
                    dbc.Col([
                        html.H6("ALTITUDE", className="text-muted"),
                        html.H1(id='alt-big', style={'fontSize': '4rem', 'fontWeight': 'bold', 'color': 'white'})
                    ], width=6),
                    dbc.Col([
                        html.H6("VELOCITY", className="text-muted"),
                        html.H1(id='vel-big', style={'fontSize': '4rem', 'fontWeight': 'bold', 'color': 'white'})
                    ], width=6),
                ])
            ], style={**CARD_STYLE, "textAlign": "center"}),

            # Graphs & Battery Section
            html.Div([
                dbc.Row([
                    # Velocity Graph
                    dbc.Col([
                        dcc.Graph(id='vel-graph', config={'displayModeBar': False})
                    ], width=8),
                    
                    # Altitude "Thermometer" Bar & Battery
                    dbc.Col([
                        # Custom Altitude Bar Title
                        html.Div("APOGEE GOAL", style={'fontSize': '10px', 'textAlign': 'center', 'marginBottom': '5px'}),
                        
                        # The Bar Container
                        html.Div([
                            # The Filling Part
                            html.Div(id='alt-bar-fill', style={
                                'width': '100%',
                                'backgroundColor': '#00ffcc',
                                'transition': 'height 0.5s',
                                'position': 'absolute',
                                'bottom': '0'
                            }),
                            # Target Line (9000m)
                            html.Div(style={
                                'position': 'absolute', 'top': '0', 'width': '100%', 
                                'borderTop': '2px dashed red'
                            }),
                            html.Div("9k", style={'position': 'absolute', 'top': '-20px', 'right': '-25px', 'color': 'red', 'fontSize': '12px'})

                        ], style={
                            'height': '200px', 
                            'width': '40px', 
                            'backgroundColor': '#333', 
                            'margin': '0 auto',
                            'position': 'relative',
                            'border': '2px solid #555',
                            'borderRadius': '5px',
                            'overflow': 'visible'
                        }),
                        
                        # Battery Icon (Custom CSS)
                        html.Div(id='battery-container', children=[
                            html.Div(id='battery-level', style={
                                'height': '100%', 'backgroundColor': '#00ff00'
                            }),
                            html.Div(id='battery-text', style={
                                'position': 'absolute', 'width': '100%', 'textAlign': 'center', 
                                'top': '2px', 'fontSize': '12px', 'fontWeight': 'bold', 'color': 'black'
                            })
                        ], style={
                            'width': '60px', 'height': '25px', 
                            'border': '2px solid white', 'borderRadius': '4px',
                            'padding': '2px', 'position': 'relative',
                            'marginTop': '40px', 'marginLeft': 'auto', 'marginRight': 'auto' # Center in column
                        })
                        
                    ], width=4, style={'display': 'flex', 'flexDirection': 'column', 'justifyContent': 'space-between'})
                ])
            ], style=CARD_STYLE)
            
        ], width=12, lg=6)
    ])
], fluid=True, style={'padding': '30px', 'minHeight': '100vh', 'fontFamily': 'Segoe UI, sans-serif'})


# --- Callbacks ---

@app.callback(
    [Output('alt-big', 'children'),
     Output('vel-big', 'children'),
     Output('lat-val', 'children'),
     Output('lon-val', 'children'),
     Output('gps-map', 'figure'),
     Output('vel-graph', 'figure'),
     Output('alt-bar-fill', 'style'), # Updates the height of the bar
     Output('battery-level', 'style'), # Updates battery color/width
     Output('battery-text', 'children'),
     Output('phase-display', 'children')],
    [Input('interval', 'n_intervals')]
)
def update_metrics(n):
    # --- SIMULATION LOGIC ---
    if mission_state['t_start'] is None:
        mission_state['t_start'] = datetime.datetime.now()
        mission_state['running'] = True
    
    elapsed = (datetime.datetime.now() - mission_state['t_start']).total_seconds()
    
    # Physics (approximate)
    burn_time = 15
    if elapsed < burn_time:
        accel = 50
        mission_state['battery'] -= 0.1
        vel = accel * elapsed
        alt = 0.5 * accel * (elapsed**2)
    else:
        # Coast
        mission_state['battery'] -= 0.05
        coast_time = elapsed - burn_time
        v_burnout = 50 * burn_time
        alt_burnout = 0.5 * 50 * (burn_time**2)
        g = 9.81
        vel = v_burnout - (g * coast_time)
        alt = alt_burnout + (v_burnout * coast_time) - (0.5 * g * (coast_time**2))

    if alt < 0: alt, vel = 0, 0 # Crash/Land
    
    # Drift position (Ireland)
    mission_state['lat'] += np.random.normal(0, 0.0001)
    mission_state['lon'] += np.random.normal(0, 0.0001)

    # History
    mission_state['time_elapsed'].append(elapsed)
    mission_state['velocity'].append(vel)
    mission_state['altitude'].append(alt)
    if len(mission_state['time_elapsed']) > 50:
        mission_state['time_elapsed'].pop(0)
        mission_state['velocity'].pop(0)
        mission_state['altitude'].pop(0)
    
    # --- UI UPDATES ---
    
    # Altitude Bar Logic
    # Calculate percentage of target (9000m) cap at 100%
    alt_pct = min(100, max(0, (alt / mission_state['apogee_target']) * 100))
    alt_style = {
        'height': f'{alt_pct}%', 
        'backgroundColor': '#00ffcc' if alt_pct < 100 else '#ff0000', # turns red at top
        'width': '100%', 'position': 'absolute', 'bottom': '0', 'transition': 'height 0.5s'
    }

    # Battery Logic
    bat = mission_state['battery']
    bat_color = '#00ff00' # Green
    if bat < 50: bat_color = '#ffff00' # Yellow
    if bat < 20: bat_color = '#ff0000' # Red
    bat_style = {'width': f'{bat}%', 'backgroundColor': bat_color, 'height': '100%'}

    # Phase Logic
    p1_icon = "✅" if alt > 100 else "○"
    p2_icon = "✅" if alt >= 9000 or (elapsed > 20 and vel < 0) else "○"
    phase_ui = html.Ul([
        html.Li(f"{p1_icon} Launch & Rail Clear", style={'listStyle': 'none', 'fontSize': '1.2rem'}),
        html.Li(f"{p2_icon} Apogee Reached", style={'listStyle': 'none', 'fontSize': '1.2rem'})
    ], className="p-0")

    return (
        f"{alt:.0f} m", 
        f"{vel:.0f} m/s", 
        f"LAT: {mission_state['lat']:.4f}", 
        f"LON: {mission_state['lon']:.4f}",
        generate_map(mission_state['lat'], mission_state['lon']),
        generate_velocity_chart(mission_state['time_elapsed'], mission_state['velocity']),
        alt_style,
        bat_style,
        f"{int(bat)}%",
        phase_ui
    )

if __name__ == '__main__':
    app.run(debug=True, port=8050)