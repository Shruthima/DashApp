from dash import Dash, html, dcc, Input, Output, State, ALL, callback_context
import dash_bootstrap_components as dbc
import dash_leaflet as dl
import pandas as pd
from datetime import datetime
import math
from google import genai  # Gemini API

# ----------------------------
# CONFIG
# ----------------------------
GEMINI_API_KEY = " "  # Replace with your Gemini API key
client = genai.Client(api_key=GEMINI_API_KEY)

app = Dash(__name__, external_stylesheets=[dbc.themes.BOOTSTRAP])
app.title = "Premier Wealth AI Assistant"

# ----------------------------
# Sample RM Excel-like data
# ----------------------------
# Columns: Name, Email, Latitude, Longitude
rm_data = [
    {"Name": "Ananya Sharma", "Email": "ananya@bank.com", "Latitude": 28.6139, "Longitude": 77.2090},
    {"Name": "Rohan Singh", "Email": "rohan@bank.com", "Latitude": 19.0760, "Longitude": 72.8777},
    {"Name": "Priya Kapoor", "Email": "priya@bank.com", "Latitude": 12.9716, "Longitude": 77.5946},
    {"Name": "Vikram Mehta", "Email": "vikram@bank.com", "Latitude": 22.5726, "Longitude": 88.3639},
    {"Name": "Sneha Iyer", "Email": "sneha@bank.com", "Latitude": 13.0827, "Longitude": 80.2707},
]
RMs = rm_data

# ----------------------------
# Sample RAG knowledge base
# ----------------------------
# Key = topic keyword, Value = description
knowledge_base = {
    "risk profiling": "Risk profiling is a method to determine an investor's risk tolerance and helps in selecting suitable financial products.",
    "mutual funds": "Mutual funds pool money from multiple investors to invest in stocks, bonds, or other assets. They are managed by professional fund managers.",
    "premier wealth account": "Premier Wealth Accounts offer personalized services, dedicated Relationship Managers, and customized investment options for high-net-worth clients.",
    "tax saving": "Tax-saving instruments in India include ELSS, PPF, and NPS. Always consult a Relationship Manager for personalized advice.",
    "portfolio diversification": "Diversifying your portfolio reduces risk by spreading investments across multiple asset classes."
}

# ----------------------------
# Haversine Distance
# ----------------------------
def haversine(lat1, lon1, lat2, lon2):
    R = 6371
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi, dlambda = math.radians(lat2-lat1), math.radians(lon2-lon1)
    a = math.sin(dphi/2)**2 + math.cos(phi1)*math.cos(phi2)*math.sin(dlambda/2)**2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
    return R * c

# ----------------------------
# APP LAYOUT
# ----------------------------
app.layout = dbc.Container([
    html.H2("🏦 Premier Wealth AI Assistant"),
    html.Hr(),

    # Chat Section
    dbc.Row([
        dbc.Col([
            dcc.Textarea(id="user-input", placeholder="Ask your Wealth Assistant...",
                         style={"width": "100%", "height": 60}),
            html.Br(),
            dbc.Button("Send", id="send-btn", color="primary", size="sm"),
            html.Br(), html.Br(),
            html.Div(id="chat-output", style={
                "whiteSpace": "pre-wrap", "border": "1px solid #ddd", "padding": "5px",
                "borderRadius": "5px", "minHeight": "100px"
            }),
            html.Br(),
            html.Div("⚠️ AI provides general educational guidance only. Consult your Relationship Manager for personalized advice.", style={"color": "red", "fontSize": "12px"})
        ])
    ]),
    html.Hr(),

    # Map + Booking side by side
    dbc.Row([
        # Map Column
        dbc.Col([
            html.H4("📍 Relationship Managers Map"),
            dbc.Button("Use My Location", id="use-location-btn", color="info", size="sm"),
            html.Div(id="nearest-rm-output", style={"color": "green", "marginTop": "5px"}),
            html.Br(),
            dl.Map(center=[20.5937, 78.9629], zoom=5, style={'width': '100%', 'height': '400px'},
                   children=[dl.TileLayer(), dl.LayerGroup(id="rm-markers")]),
            dcc.Store(id="highlighted-marker", data={})
        ], width=6),

        # Booking Column
        dbc.Col([
            html.H4("📅 Book Appointment"),
            dbc.Row([
                dbc.Col(dcc.Input(id="name", placeholder="Full Name", type="text"), width=6),
                dbc.Col(dcc.Input(id="email", placeholder="Email", type="email"), width=6),
            ]),
            html.Br(),
            dbc.Row([
                dbc.Col(dcc.Dropdown(
                    id="rm-dropdown",
                    options=[{"label": rm['Name'], "value": rm['Email']} for rm in RMs],
                    placeholder="Select RM by Name"
                ), width=12)
            ]),
            html.Br(),
            dbc.Row([
                dbc.Col(dcc.DatePickerSingle(
                    id="date", min_date_allowed=datetime.today().date(),
                    date=datetime.today().date(), display_format="DD-MM-YYYY",
                    style={"width": "100%"}), width=6),
                dbc.Col(dcc.Dropdown(
                    id="time", options=[{"label": f"{h:02d}:00", "value": f"{h:02d}:00"} for h in range(9,18)],
                    placeholder="Select Time", style={"width": "100%"}), width=6)
            ]),
            html.Br(),
            dbc.Row([dbc.Col(dcc.Input(id="rm-email", placeholder="Select RM Email", type="text", disabled=True), width=12)]),
            html.Br(),
            dbc.Button("Confirm Appointment", id="book-btn", color="success"),
            html.Br(),
            html.Div(id="booking-output", style={"marginTop": "15px", "color": "green"})
        ], width=6)
    ])
])

# ----------------------------
# CHAT CALLBACK with RAG
# ----------------------------
@app.callback(
    Output("chat-output", "children"),
    Input("send-btn", "n_clicks"),
    State("user-input", "value"),
    prevent_initial_call=True
)
def generate_response(n_clicks, user_text):
    if not user_text:
        return "Please enter a query."

    # ----------------------------
    # Retrieve relevant info (simple keyword matching)
    # ----------------------------
    retrieved_info = []
    for key, value in knowledge_base.items():
        if key in user_text.lower():
            retrieved_info.append(value)

    context_text = "\n".join(retrieved_info) if retrieved_info else "No specific info found in knowledge base."

    # ----------------------------
    # Professional system prompt
    # ----------------------------
    system_prompt = f"""
You are a professional Premier Wealth Banking Assistant.
Provide general financial guidance only, educational content, no guarantees.
Context: {context_text}
Client Query: {user_text}
Always remain formal and neutral. Suggest RM booking if client asks personalized advice.
"""

    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=[system_prompt]
    )

    # Safety layer
    response_text = response.text
    warning_phrases = ["you will", "guaranteed", "sure to", "promise"]
    for phrase in warning_phrases:
        if phrase in response_text.lower():
            response_text = "⚠️ Reminder: AI provides general guidance only. " + response_text

    # Auto RM suggestion for sensitive keywords
    if any(word in user_text.lower() for word in ["invest", "portfolio", "buy", "sell", "tax"]):
        response_text += "\n\n💡 Please consider booking an appointment with your Relationship Manager for personalized guidance."

    return f"👤 You:\n{user_text}\n\n🤖 AI:\n{response_text}"

# ----------------------------
# Load RM markers
# ----------------------------
@app.callback(
    Output("rm-markers", "children"),
    Input("highlighted-marker", "data")
)
def load_rm_markers(highlighted_marker):
    markers = []
    for rm in RMs:
        color = "red" if highlighted_marker.get("email") == rm["Email"] else "blue"
        markers.append(
            dl.CircleMarker(
                center=[rm["Latitude"], rm["Longitude"]],
                radius=10,
                color=color,
                fill=True,
                fillOpacity=0.8,
                children=dl.Tooltip(rm["Name"]),
                id={"type": "rm-marker", "index": rm["Email"]}
            )
        )
    return markers

# ----------------------------
# Marker click / Use Location / Dropdown
# ----------------------------
@app.callback(
    Output("nearest-rm-output", "children"),
    Output("rm-email", "value"),
    Output("highlighted-marker", "data"),
    Input({"type": "rm-marker", "index": ALL}, "n_clicks"),
    Input("use-location-btn", "n_clicks"),
    Input("rm-dropdown", "value"),
    State("highlighted-marker", "data"),
    prevent_initial_call=True
)
def select_rm(marker_clicks, location_clicks, dropdown_value, highlighted_marker):
    ctx = callback_context
    triggered = ctx.triggered[0]["prop_id"].split(".")[0]

    # Marker click
    if "rm-marker" in triggered:
        clicks = [0 if n is None else n for n in marker_clicks]
        clicked_index = clicks.index(max(clicks))
        rm = RMs[clicked_index]
        return f"Selected RM: {rm['Name']} ({rm['Email']})", rm["Email"], {"email": rm["Email"]}

    # Use My Location (simulated)
    elif triggered == "use-location-btn":
        user_lat, user_lon = 28.6139, 77.2090  # Delhi demo
        distances = [haversine(user_lat, user_lon, rm["Latitude"], rm["Longitude"]) for rm in RMs]
        min_index = distances.index(min(distances))
        rm = RMs[min_index]
        return f"Nearest RM: {rm['Name']} ({rm['Email']})", rm["Email"], {"email": rm["Email"]}

    # Dropdown
    elif triggered == "rm-dropdown" and dropdown_value:
        rm = next(r for r in RMs if r["Email"] == dropdown_value)
        return f"Selected RM: {rm['Name']} ({rm['Email']})", rm["Email"], {"email": rm["Email"]}

    return "", "", highlighted_marker

# ----------------------------
# Booking callback
# ----------------------------
@app.callback(
    Output("booking-output", "children"),
    Input("book-btn", "n_clicks"),
    State("name", "value"),
    State("email", "value"),
    State("date", "date"),
    State("time", "value"),
    State("rm-email", "value"),
    prevent_initial_call=True
)
def book_appointment(n_clicks, name, email, date, time, rm_email):
    if not all([name, email, date, time, rm_email]):
        return "Please fill all fields."
    booking_datetime = datetime.strptime(f"{date} {time}", "%Y-%m-%d %H:%M")
    return f"""
✅ Appointment Confirmed
Client: {name}
RM: {rm_email}
Date & Time: {booking_datetime}
RM will contact you at {email}.
"""

# ----------------------------
# RUN APP
# ----------------------------
if __name__ == "__main__":
    app.run(debug=True)