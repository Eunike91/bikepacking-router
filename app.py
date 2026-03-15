"""
Bikepacking Route Optimizer Server
REST API for generating optimized cycling routes with physics-based time estimates
"""

from flask import Flask, request, jsonify, send_file
from flask_cors import CORS
import os
from datetime import datetime
from dotenv import load_dotenv
from physics_model import CyclingPhysicsModel
from route_optimizer import RouteOptimizer
from brouter_optimizer import BRouterOptimizer
from gpx_generator import GPXGenerator
from traffic_manager import TrafficManager
from bypass_router import BypassRouter
from wind_manager import WindManager
import tempfile
import shutil
from datetime import datetime

load_dotenv()

app = Flask(__name__)
CORS(app)

# API Keys from environment
GRAPHHOPPER_API_KEY = os.getenv('GRAPHHOPPER_API_KEY', '')
OPENWEATHER_API_KEY = os.getenv('OPENWEATHER_API_KEY', '')
WINDY_API_KEY = os.getenv('WINDY_API_KEY', '')

# Initialize components
gpx_generator = GPXGenerator()


@app.route('/', methods=['GET'])
def index():
    """Homepage with interactive route calculator"""
    html = """
    <!DOCTYPE html>
    <html>
    <head>
        <title>Bikepacking Route Optimizer</title>
        <style>
            body { font-family: Arial, sans-serif; max-width: 1200px; margin: 20px auto; padding: 20px; background: #f5f5f5; }
            h1 { color: #2c3e50; }
            h2 { color: #34495e; margin-top: 30px; }
            .container { display: grid; grid-template-columns: 1fr 1fr; gap: 20px; }
            .form-section, .results-section { background: white; padding: 20px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }
            .form-group { margin-bottom: 15px; }
            label { display: block; font-weight: bold; margin-bottom: 5px; color: #555; }
            input, select { width: 100%%; padding: 8px; border: 1px solid #ddd; border-radius: 4px; box-sizing: border-box; }
            button { background: #3498db; color: white; padding: 12px 24px; border: none; border-radius: 4px; cursor: pointer; font-size: 16px; width: 100%%; }
            button:hover { background: #2980b9; }
            button:disabled { background: #95a5a6; cursor: not-allowed; }
            .status { background: #e8f4f8; padding: 15px; margin: 10px 0; border-radius: 5px; }
            .status-ok { color: green; font-weight: bold; }
            .status-error { color: red; font-weight: bold; }
            .results { margin-top: 20px; }
            .route-card { background: #f8f9fa; padding: 15px; margin: 10px 0; border-radius: 5px; border-left: 4px solid #3498db; }
            .route-card.alternative { border-left-color: #e67e22; }
            .route-stat { display: inline-block; margin-right: 20px; }
            .route-stat strong { color: #2c3e50; }
            .download-btn { background: #27ae60; margin-top: 10px; padding: 8px 16px; display: inline-block; }
            .download-btn:hover { background: #229954; }
            .error { background: #fee; color: #c33; padding: 15px; border-radius: 5px; margin: 10px 0; }
            .loading { color: #3498db; font-style: italic; }
            .collapsible { cursor: pointer; background: #34495e; color: white; padding: 10px; margin-top: 20px; border-radius: 4px; }
            .collapsible:hover { background: #2c3e50; }
            .collapsible-content { display: none; background: #ecf0f1; padding: 15px; border-radius: 4px; margin-top: 5px; }
            .info-text { color: #7f8c8d; font-size: 14px; margin-top: 5px; }
            .data-availability { background: #f8f9fa; padding: 15px; margin: 15px 0; border-radius: 5px; border-left: 4px solid #3498db; }
            .availability-item { display: inline-block; margin-right: 25px; padding: 8px 12px; border-radius: 4px; }
            .availability-item.available { background: #d4edda; color: #155724; }
            .availability-item.unavailable { background: #f8d7da; color: #721c24; }
            .wind-info, .traffic-info { background: #e8f4f8; padding: 12px; margin: 10px 0; border-radius: 4px; }
            .traffic-info { background: #fff3cd; }
        </style>
    </head>
    <body>
        <h1>🚴 Bikepacking Route Optimizer</h1>
        <div class="status">
            <p>GraphHopper API: <span class="%s">%s</span></p>
            <p>OpenWeather API: <span class="%s">%s</span></p>
        </div>

        <div class="container">
            <div class="form-section">
                <h2>Route Calculator</h2>
                <form id="routeForm">
                    <h3>Coordinates</h3>
                    <div class="form-group">
                        <label>Start Latitude</label>
                        <input type="number" step="any" id="startLat" value="48.228764" required>
                        <p class="info-text">Example: 48.228764 (Vienna)</p>
                    </div>
                    <div class="form-group">
                        <label>Start Longitude</label>
                        <input type="number" step="any" id="startLon" value="16.347252" required>
                        <p class="info-text">Example: 16.347252 (Vienna)</p>
                    </div>
                    <div class="form-group">
                        <label>End Latitude</label>
                        <input type="number" step="any" id="endLat" value="48.488323" required>
                    </div>
                    <div class="form-group">
                        <label>End Longitude</label>
                        <input type="number" step="any" id="endLon" value="15.434066" required>
                    </div>

                    <h3>Rider Profile</h3>
                    <div class="form-group">
                        <label>Your Weight (kg)</label>
                        <input type="number" id="weight" value="58" required>
                    </div>
                    <div class="form-group">
                        <label>FTP - Functional Threshold Power (watts)</label>
                        <input type="number" id="ftp" value="210" required>
                        <p class="info-text">Your sustainable power output. If unknown: ~2.5 W/kg recreational, ~3.5 W/kg fit, ~4+ W/kg racer</p>
                    </div>
                    <div class="form-group">
                        <label>Bike + Gear Weight (kg)</label>
                        <input type="number" id="bikeWeight" value="10" required>
                    </div>
                    <div class="form-group">
                        <label>Riding Position</label>
                        <select id="position">
                            <option value="drops">Drops (most aero)</option>
                            <option value="hoods" selected>Hoods (standard)</option>
                            <option value="tops">Tops (relaxed)</option>
                            <option value="upright">Upright (touring)</option>
                        </select>
                    </div>

                    <h3>Route Preferences</h3>
                    <div class="form-group">
                        <label>Departure Date & Time (optional - enables wind/traffic)</label>
                        <input type="datetime-local" id="departureTime" value="2026-03-13T08:00">
                        <p class="info-text">Leave empty for route-only calculation. Set to enable wind and traffic analysis.</p>
                    </div>

                    <button type="submit" id="submitBtn">Calculate Route</button>
                </form>
            </div>

            <div class="results-section">
                <h2>Results</h2>
                <div id="results">
                    <p style="color: #7f8c8d;">Enter coordinates and click "Calculate Route" to see results.</p>
                </div>
            </div>
        </div>

        <div class="collapsible" onclick="toggleDocs()">📖 API Documentation (click to expand)</div>
        <div class="collapsible-content" id="docs">
            <h3>Command Line Usage</h3>
            <pre>curl -X POST http://localhost:5001/route/simple \\
  -H "Content-Type: application/json" \\
  -d '{
    "start": {"lat": 52.5200, "lon": 13.4050},
    "end": {"lat": 52.5100, "lon": 13.3800},
    "ftp": 250,
    "weight": 75
  }'</pre>
        </div>

        <script>
            function toggleDocs() {
                const docs = document.getElementById('docs');
                docs.style.display = docs.style.display === 'block' ? 'none' : 'block';
            }

            document.getElementById('routeForm').addEventListener('submit', async (e) => {
                e.preventDefault();

                const submitBtn = document.getElementById('submitBtn');
                const resultsDiv = document.getElementById('results');

                submitBtn.disabled = true;
                submitBtn.textContent = 'Calculating...';
                resultsDiv.innerHTML = '<p class="loading">Calculating route with physics model and weather data...</p>';

                const requestData = {
                    start: {
                        lat: parseFloat(document.getElementById('startLat').value),
                        lon: parseFloat(document.getElementById('startLon').value)
                    },
                    end: {
                        lat: parseFloat(document.getElementById('endLat').value),
                        lon: parseFloat(document.getElementById('endLon').value)
                    },
                    rider_profile: {
                        rider_weight_kg: parseFloat(document.getElementById('weight').value),
                        bike_weight_kg: parseFloat(document.getElementById('bikeWeight').value),
                        ftp_watts: parseFloat(document.getElementById('ftp').value),
                        sustained_power_pct: 0.75,
                        position: document.getElementById('position').value
                    }
                };

                // Add departure time if provided
                const departureTime = document.getElementById('departureTime').value;
                if (departureTime) {
                    requestData.departure_time = departureTime + ':00';  // Add seconds
                }

                try {
                    const response = await fetch('/route/brouter', {
                        method: 'POST',
                        headers: {
                            'Content-Type': 'application/json'
                        },
                        body: JSON.stringify(requestData)
                    });

                    const data = await response.json();

                    if (data.error) {
                        resultsDiv.innerHTML = `<div class="error"><strong>Error:</strong> ${data.error}</div>`;
                    } else {
                        displayResults(data);
                    }
                } catch (error) {
                    resultsDiv.innerHTML = `<div class="error"><strong>Error:</strong> ${error.message}</div>`;
                } finally {
                    submitBtn.disabled = false;
                    submitBtn.textContent = 'Calculate Route';
                }
            });

            function displayResults(data) {
                const resultsDiv = document.getElementById('results');
                const routes = data.routes || [];
                const tempDir = data.temp_dir;
                const metadata = data.metadata || {};
                const availability = metadata.data_availability || {};

                let html = '';

                // Data availability status (if departure time was provided)
                if (metadata.departure_time) {
                    html += '<div class="data-availability">';
                    html += '<h3>📊 Data Sources</h3>';

                    const windAvailable = availability.wind_data;
                    const trafficAvailable = availability.traffic_data;

                    html += `<span class="availability-item ${windAvailable ? 'available' : 'unavailable'}">`;
                    html += `${windAvailable ? '✅' : '❌'} Wind Data ${windAvailable ? 'Available' : 'Unavailable'}`;
                    html += '</span>';

                    html += `<span class="availability-item ${trafficAvailable ? 'available' : 'unavailable'}">`;
                    html += `${trafficAvailable ? '✅' : '❌'} Traffic Data ${trafficAvailable ? 'Available' : 'Unavailable'}`;
                    html += '</span>';
                    html += '</div>';
                }

                // Wind analysis (if available)
                if (data.wind_analysis) {
                    const wind = data.wind_analysis;
                    html += '<div class="wind-info">';
                    html += '<h3>🌬️ Wind Impact</h3>';
                    html += `<p><strong>${wind.wind_summary}</strong></p>`;
                    html += `<p>Time impact: ${wind.wind_impact_minutes > 0 ? '+' : ''}${wind.wind_impact_minutes.toFixed(1)} minutes</p>`;
                    html += `<p>Without wind: ${Math.floor(wind.time_without_wind_minutes)} min | With wind: ${Math.floor(wind.time_with_wind_minutes)} min</p>`;
                    html += '</div>';
                }

                // Traffic analysis (if available)
                if (data.traffic_analysis && data.traffic_analysis.traffic_data_available) {
                    const traffic = data.traffic_analysis;
                    html += '<div class="traffic-info">';
                    html += '<h3>🚦 Traffic Analysis</h3>';
                    html += `<p><strong>${traffic.recommendation}</strong></p>`;
                    if (traffic.direct_route) {
                        html += `<p>Traffic delay: +${traffic.direct_route.traffic_delay_minutes.toFixed(0)} min</p>`;
                    }
                    if (traffic.rush_hour_cities && traffic.rush_hour_cities.length > 0) {
                        html += `<p>Rush hour cities: ${traffic.rush_hour_cities.map(c => c.name).join(', ')}</p>`;
                    }
                    html += '</div>';
                }

                // Show main route
                if (routes.length > 0) {
                    const route = routes[0];
                    html += '<h3>🛣️ Fastest Route</h3>';
                    html += '<div class="route-card">';
                    html += `<p><strong>${route.name}</strong></p>`;
                    html += `<div class="route-stat"><strong>Distance:</strong> ${route.distance_km.toFixed(1)} km</div>`;

                    // Use final_time_minutes if available (includes wind/traffic), otherwise physics_time_minutes
                    const displayTime = route.final_time_minutes || route.physics_time_minutes;
                    html += `<div class="route-stat"><strong>Time:</strong> ${Math.floor(displayTime / 60)}h ${Math.round(displayTime %% 60)}m</div>`;

                    html += `<div class="route-stat"><strong>Elevation:</strong> ${route.elevation_gain_m.toFixed(0)} m</div>`;
                    html += `<div class="route-stat"><strong>Avg Speed:</strong> ${route.avg_speed_kmh.toFixed(1)} km/h</div>`;

                    // Show breakdown if wind impact exists
                    if (route.wind_impact_minutes !== undefined) {
                        html += `<br><p style="font-size: 14px; color: #7f8c8d; margin-top: 8px;">`;
                        html += `Base time: ${Math.floor(route.physics_time_minutes / 60)}h ${Math.round(route.physics_time_minutes %% 60)}m | `;
                        html += `Wind: ${route.wind_impact_minutes > 0 ? '+' : ''}${route.wind_impact_minutes.toFixed(0)}min`;
                        html += `</p>`;
                    }

                    const gpxFile = data.gpx_files[route.profile];
                    if (gpxFile) {
                        html += `<br><button class="download-btn" onclick="downloadGPX('${gpxFile}', '${tempDir}')">📥 Download GPX</button>`;
                    }
                    html += '</div>';
                }

                // Show bypass routes if available
                if (data.traffic_analysis && data.traffic_analysis.bypass_routes) {
                    data.traffic_analysis.bypass_routes.forEach(bypass => {
                        html += `<h3>🔀 ${bypass.name}</h3>`;
                        html += '<div class="route-card alternative">';
                        html += `<div class="route-stat"><strong>Distance:</strong> ${bypass.distance_km.toFixed(1)} km</div>`;
                        html += `<div class="route-stat"><strong>Time:</strong> ${Math.floor(bypass.total_time_minutes / 60)}h ${Math.round(bypass.total_time_minutes %% 60)}m</div>`;
                        html += `<div class="route-stat"><strong>Elevation:</strong> ${bypass.elevation_gain_m.toFixed(0)} m</div>`;
                        html += `<p style="margin-top: 10px; color: #e67e22;"><strong>Saves ${bypass.time_saved_vs_direct_minutes.toFixed(0)} minutes vs direct route</strong></p>`;

                        const cityName = bypass.city_avoided.toLowerCase().replace(' ', '_');
                        const gpxFile = data.gpx_files[`bypass_${cityName}`];
                        if (gpxFile) {
                            html += `<br><button class="download-btn" onclick="downloadGPX('${gpxFile}', '${tempDir}')">📥 Download GPX</button>`;
                        }
                        html += '</div>';
                    });
                }

                resultsDiv.innerHTML = html;
            }

            function downloadGPX(filename, tempDir) {
                window.location.href = `/download/${filename}?temp_dir=${tempDir}`;
            }
        </script>
    </body>
    </html>
    """ % (
        'status-ok' if GRAPHHOPPER_API_KEY else 'status-error',
        'Configured ✓' if GRAPHHOPPER_API_KEY else 'Missing ✗',
        'status-ok' if OPENWEATHER_API_KEY else 'status-error',
        'Configured ✓' if OPENWEATHER_API_KEY else 'Missing ✗'
    )
    return html


@app.route('/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify({
        'status': 'healthy',
        'timestamp': datetime.now().isoformat(),
        'apis': {
            'graphhopper': 'configured' if GRAPHHOPPER_API_KEY else 'missing',
            'openweather': 'configured' if OPENWEATHER_API_KEY else 'missing'
        }
    })


@app.route('/route', methods=['POST'])
def calculate_route():
    """
    Calculate optimized route with physics-based estimates

    Request body:
    {
        "start": {"lat": 48.8566, "lon": 2.3522},
        "end": {"lat": 48.8584, "lon": 2.2945},
        "rider_profile": {
            "rider_weight_kg": 75,
            "bike_weight_kg": 12,
            "ftp_watts": 250,
            "sustained_power_pct": 0.75,  // Optional, default 0.75
            "position": "hoods"  // Optional: drops, hoods, tops, upright
        },
        "thresholds": {
            "distance_saved_km": 20,  // Optional, default 20
            "time_saved_min": 45      // Optional, default 45
        },
        "output_format": "json"  // or "gpx"
    }

    Response (JSON format):
    {
        "recommended_route": {
            "distance_km": 45.2,
            "time_hours": 2.3,
            "time_minutes": 138,
            "elevation_gain_m": 450,
            "avg_speed_kmh": 19.6,
            "route_type": "road",
            "surface_breakdown": {"paved": 95, "gravel": 5},
            "wind_impact": "Light headwind (12 km/h)"
        },
        "alternatives": [
            {
                "distance_km": 25.5,
                "time_hours": 1.5,
                "time_minutes": 90,
                "route_type": "mixed",
                "savings": {
                    "distance_km": 19.7,
                    "time_minutes": 48
                }
            }
        ],
        "gpx_files": ["route_road.gpx", "route_alternative.gpx"]
    }
    """
    try:
        data = request.json

        # Validate input
        if not data or 'start' not in data or 'end' not in data or 'rider_profile' not in data:
            return jsonify({
                'error': 'Missing required fields: start, end, rider_profile'
            }), 400

        start = data['start']
        end = data['end']
        rider_profile = data['rider_profile']

        # Validate rider profile
        required_fields = ['rider_weight_kg', 'bike_weight_kg', 'ftp_watts']
        for field in required_fields:
            if field not in rider_profile:
                return jsonify({'error': f'Missing rider_profile field: {field}'}), 400

        # Get thresholds
        thresholds = data.get('thresholds', {})
        thresholds.setdefault('distance_saved_km', 20)
        thresholds.setdefault('time_saved_min', 45)

        # Initialize physics model
        physics_model = CyclingPhysicsModel(rider_profile)

        # Initialize route optimizer
        optimizer = RouteOptimizer(GRAPHHOPPER_API_KEY, OPENWEATHER_API_KEY)

        # Calculate routes
        comparison = optimizer.compare_routes(
            float(start['lat']),
            float(start['lon']),
            float(end['lat']),
            float(end['lon']),
            physics_model,
            thresholds
        )

        if 'error' in comparison:
            return jsonify(comparison), 500

        # Generate GPX files
        gpx_files = []
        temp_dir = tempfile.mkdtemp()

        # Primary route GPX
        primary_file = os.path.join(temp_dir, 'route_road.gpx')
        gpx_generator.save_gpx(
            comparison['recommended_route'],
            primary_file,
            "Bikepacking Route (Road)"
        )
        gpx_files.append(primary_file)

        # Alternative route GPX (if exists)
        if comparison['alternatives']:
            alt_file = os.path.join(temp_dir, 'route_alternative.gpx')
            gpx_generator.save_gpx(
                comparison['alternatives'][0],
                alt_file,
                "Bikepacking Route (Alternative - Shorter)"
            )
            gpx_files.append(alt_file)

        # Return based on output format
        output_format = data.get('output_format', 'json')

        if output_format == 'gpx':
            # Return GPX files as zip archive
            import zipfile
            zip_path = os.path.join(temp_dir, 'routes.zip')

            with zipfile.ZipFile(zip_path, 'w') as zipf:
                for gpx_file in gpx_files:
                    zipf.write(gpx_file, os.path.basename(gpx_file))

            return send_file(
                zip_path,
                mimetype='application/zip',
                as_attachment=True,
                download_name=f'bikepacking_routes_{datetime.now().strftime("%Y%m%d_%H%M%S")}.zip'
            )
        else:
            # Return JSON with file paths
            result = {
                'recommended_route': comparison['recommended_route'],
                'alternatives': comparison['alternatives'],
                'gpx_files': [os.path.basename(f) for f in gpx_files],
                'temp_dir': temp_dir,  # For downloading files
                'metadata': {
                    'start_coords': {'lat': start['lat'], 'lon': start['lon']},
                    'end_coords': {'lat': end['lat'], 'lon': end['lon']},
                    'timestamp': datetime.now().isoformat(),
                    'rider_profile': rider_profile,
                    'thresholds': thresholds
                }
            }

            return jsonify(result)

    except Exception as e:
        import traceback
        return jsonify({
            'error': str(e),
            'traceback': traceback.format_exc()
        }), 500


@app.route('/download/<path:filename>', methods=['GET'])
def download_gpx(filename):
    """Download individual GPX file"""
    # This would need proper security in production
    # For now, assumes files are in /tmp
    temp_dir = request.args.get('temp_dir', '/tmp')
    file_path = os.path.join(temp_dir, filename)

    if os.path.exists(file_path):
        return send_file(
            file_path,
            mimetype='application/gpx+xml',
            as_attachment=True,
            download_name=filename
        )
    else:
        return jsonify({'error': 'File not found'}), 404


@app.route('/route/simple', methods=['POST'])
def calculate_simple_route():
    """
    Simplified endpoint with default parameters

    Request body:
    {
        "start": {"lat": 48.8566, "lon": 2.3522},
        "end": {"lat": 48.8584, "lon": 2.2945},
        "ftp": 250,  // Your FTP in watts
        "weight": 75  // Your weight in kg (bike weight estimated at 12kg)
    }
    """
    try:
        data = request.json

        # Validate input
        if not data or 'start' not in data or 'end' not in data:
            return jsonify({'error': 'Missing required fields: start, end'}), 400

        start = data['start']
        end = data['end']

        # Build rider profile with defaults
        rider_profile = {
            'rider_weight_kg': data.get('weight', 75),
            'bike_weight_kg': data.get('bike_weight', 12),
            'ftp_watts': data.get('ftp', 250),
            'sustained_power_pct': 0.75,
            'position': 'hoods'
        }

        # Build thresholds with defaults
        thresholds = {
            'distance_saved_km': data.get('distance_threshold', 20),
            'time_saved_min': data.get('time_threshold', 45)
        }

        output_format = data.get('output_format', 'json')

        # Initialize physics model
        physics_model = CyclingPhysicsModel(rider_profile)

        # Initialize route optimizer
        optimizer = RouteOptimizer(GRAPHHOPPER_API_KEY, OPENWEATHER_API_KEY)

        # Calculate routes
        comparison = optimizer.compare_routes(
            float(start['lat']),
            float(start['lon']),
            float(end['lat']),
            float(end['lon']),
            physics_model,
            thresholds
        )

        if 'error' in comparison:
            return jsonify(comparison), 500

        # Generate GPX files
        gpx_files = []
        temp_dir = tempfile.mkdtemp()

        # Primary route GPX
        primary_file = os.path.join(temp_dir, 'route_road.gpx')
        gpx_generator.save_gpx(
            comparison['recommended_route'],
            primary_file,
            "Bikepacking Route (Road)"
        )
        gpx_files.append(primary_file)

        # Alternative route GPX (if exists)
        if comparison['alternatives']:
            alt_file = os.path.join(temp_dir, 'route_alternative.gpx')
            gpx_generator.save_gpx(
                comparison['alternatives'][0],
                alt_file,
                "Bikepacking Route (Alternative - Shorter)"
            )
            gpx_files.append(alt_file)

        # Return based on output format
        if output_format == 'gpx':
            # Return GPX files as zip archive
            import zipfile
            zip_path = os.path.join(temp_dir, 'routes.zip')

            with zipfile.ZipFile(zip_path, 'w') as zipf:
                for gpx_file in gpx_files:
                    zipf.write(gpx_file, os.path.basename(gpx_file))

            return send_file(
                zip_path,
                mimetype='application/zip',
                as_attachment=True,
                download_name=f'bikepacking_routes_{datetime.now().strftime("%Y%m%d_%H%M%S")}.zip'
            )
        else:
            # Return JSON with file paths
            result = {
                'recommended_route': comparison['recommended_route'],
                'alternatives': comparison['alternatives'],
                'gpx_files': [os.path.basename(f) for f in gpx_files],
                'temp_dir': temp_dir,
                'metadata': {
                    'start_coords': {'lat': start['lat'], 'lon': start['lon']},
                    'end_coords': {'lat': end['lat'], 'lon': end['lon']},
                    'timestamp': datetime.now().isoformat(),
                    'rider_profile': rider_profile,
                    'thresholds': thresholds
                }
            }

            return jsonify(result)

    except Exception as e:
        import traceback
        return jsonify({
            'error': str(e),
            'traceback': traceback.format_exc()
        }), 500


@app.route('/route/brouter', methods=['POST'])
def calculate_brouter_route():
    """
    NEW: Calculate routes using BRouter with proper segment-based physics
    UPDATED: Now includes traffic-aware routing with city bypass options

    Request body:
    {
        "start": {"lat": 48.8566, "lon": 2.3522},
        "end": {"lat": 48.8584, "lon": 2.2945},
        "rider_profile": {
            "rider_weight_kg": 75,
            "bike_weight_kg": 12,
            "ftp_watts": 250,
            "sustained_power_pct": 0.75,
            "position": "hoods"
        },
        "departure_time": "2026-03-13T08:00:00"  // Optional: ISO format datetime for traffic analysis
    }

    Response (without departure_time):
    {
        "routes": [
            {
                "name": "Fastest (Road)",
                "distance_km": 45.2,
                "brouter_time": "2h 15m",
                "physics_time": "2h 35m",
                "elevation_gain_m": 450,
                "avg_speed_kmh": 17.5,
                "is_fastest_brouter": true,
                "is_fastest_physics": false
            },
            ...
        ],
        "fastest_by_brouter": "Fastest (Road)",
        "fastest_by_physics": "Shortest Distance"
    }

    Response (with departure_time):
    {
        "routes": [...],  // Same as above
        "traffic_analysis": {
            "direct_route": {...},
            "bypass_routes": [...],
            "recommendation": "...",
            "rush_hour_cities": [...]
        },
        "gpx_files": {
            "fastbike": "route_fastbike.gpx",
            "bypass_vienna": "route_bypass_vienna.gpx"  // If bypass recommended
        }
    }
    """
    try:
        data = request.json

        # Validate input
        if not data or 'start' not in data or 'end' not in data:
            return jsonify({'error': 'Missing required fields: start, end'}), 400

        start = data['start']
        end = data['end']
        departure_time_str = data.get('departure_time')  # Optional

        # Get rider profile (with defaults)
        rider_profile = data.get('rider_profile', {})
        rider_profile.setdefault('rider_weight_kg', 75)
        rider_profile.setdefault('bike_weight_kg', 12)
        rider_profile.setdefault('ftp_watts', 250)
        rider_profile.setdefault('sustained_power_pct', 0.75)
        rider_profile.setdefault('position', 'hoods')

        # Initialize physics model
        physics_model = CyclingPhysicsModel(rider_profile)

        # Initialize BRouter optimizer
        optimizer = BRouterOptimizer()

        # Calculate all routes
        result = optimizer.optimize_routes(
            float(start['lat']),
            float(start['lon']),
            float(end['lat']),
            float(end['lon']),
            physics_model
        )

        # Generate GPX files for all routes
        temp_dir = tempfile.mkdtemp()
        gpx_files = {}

        for route in result['routes']:
            filename = f"route_{route['profile']}.gpx"
            filepath = os.path.join(temp_dir, filename)

            # Create minimal route data for GPX generator
            gpx_data = {
                'distance_km': route['distance_km'],
                'time_hours': route['physics_time_minutes'] / 60,
                'elevation_gain_m': route['elevation_gain_m'],
                'avg_speed_kmh': route['avg_speed_kmh'],
                'route_type': route['surface_type'],
                'points': route['coordinates']
            }

            gpx_generator.save_gpx(gpx_data, filepath, route['name'])
            gpx_files[route['profile']] = filename

        # Initialize data availability flags
        wind_data_available = False
        traffic_data_available = False

        # If departure_time provided, add wind and traffic analysis
        if departure_time_str:
            try:
                # Parse departure time
                departure_time = datetime.fromisoformat(departure_time_str.replace('Z', '+00:00'))

                # Try to fetch wind data (optional - continue if it fails)
                wind_samples = []
                if WINDY_API_KEY:
                    try:
                        print(f"Fetching wind data for route...")
                        wind_mgr = WindManager(WINDY_API_KEY)
                        # Get coordinates from fastest route for wind sampling
                        fastest_route = result['routes'][0]
                        wind_samples = wind_mgr.sample_route_wind(
                            fastest_route['coordinates'],
                            departure_time,
                            sample_interval_km=20
                        )
                        if wind_samples:
                            wind_data_available = True
                            print(f"✓ Wind data sampled at {len(wind_samples)} points")
                        else:
                            print("Wind API unavailable - continuing without wind data")
                    except Exception as wind_error:
                        print(f"Wind data fetch failed: {wind_error}")
                        print("Continuing without wind data")
                else:
                    print("No Windy API key - skipping wind analysis")

                # Calculate wind impact for ALL routes if wind data available
                if wind_data_available:
                    try:
                        print("Calculating wind impact for all routes...")

                        for route in result['routes']:
                            # Use segments that were already calculated (don't re-fetch from BRouter)
                            segments = route.get('segments', [])

                            if not segments:
                                print(f"Warning: No segments found for {route['name']}, skipping wind calculation")
                                route['final_time_minutes'] = route['physics_time_minutes']
                                continue

                            wind_result = physics_model.calculate_route_time_with_wind(
                                segments,
                                wind_samples,
                                surface_type=route.get('surface_type', 'road')
                            )

                            # Store wind impact for this route
                            route['wind_impact_minutes'] = wind_result['wind_impact_minutes']
                            route['wind_summary'] = wind_result['wind_summary']
                            route['final_time_minutes'] = wind_result['total_time_minutes']

                            print(f"  {route['name']}: {route['wind_impact_minutes']:+.1f} min wind impact -> {route['final_time_minutes']:.1f} min total")

                        # Find fastest route AFTER applying wind
                        fastest_route_with_wind = min(result['routes'], key=lambda r: r['final_time_minutes'])

                        print(f"✓ Fastest route with wind: {fastest_route_with_wind['name']} ({fastest_route_with_wind['final_time_minutes']:.1f} min)")

                        # Add wind analysis summary for the fastest route
                        result['wind_analysis'] = {
                            'wind_impact_minutes': fastest_route_with_wind['wind_impact_minutes'],
                            'wind_summary': fastest_route_with_wind['wind_summary'],
                            'time_with_wind_minutes': fastest_route_with_wind['final_time_minutes'],
                            'time_without_wind_minutes': fastest_route_with_wind['physics_time_minutes'],
                            'wind_samples': wind_samples,
                            'fastest_route_name': fastest_route_with_wind['name']
                        }

                        # Re-sort routes by final time (with wind)
                        result['routes'].sort(key=lambda r: r['final_time_minutes'])

                    except Exception as e:
                        print(f"Wind calculation failed: {e}")
                        import traceback
                        traceback.print_exc()
                        # Continue without wind - set final_time to base time
                        for route in result['routes']:
                            route['final_time_minutes'] = route['physics_time_minutes']
                else:
                    # No wind data - final time is just physics time
                    for route in result['routes']:
                        route['final_time_minutes'] = route['physics_time_minutes']

                # Try to analyze traffic (optional - continue if it fails)
                try:
                    print("Analyzing traffic...")
                    traffic_mgr = TrafficManager(tomtom_api_key='')
                    bypass_router = BypassRouter()

                    traffic_result = bypass_router.compare_routes_with_traffic(
                        float(start['lat']),
                        float(start['lon']),
                        float(end['lat']),
                        float(end['lon']),
                        departure_time,
                        physics_model,
                        traffic_mgr
                    )

                    result['traffic_analysis'] = traffic_result
                    traffic_data_available = traffic_result.get('traffic_data_available', False)

                    if traffic_data_available:
                        print(f"✓ Traffic analysis complete")
                    else:
                        print("Traffic data unavailable - continuing without traffic analysis")

                    # Generate GPX for bypass routes (if any)
                    for bypass_route in traffic_result.get('bypass_routes', []):
                        city_name = bypass_route['city_avoided'].lower().replace(' ', '_')
                        filename = f"route_bypass_{city_name}.gpx"
                        filepath = os.path.join(temp_dir, filename)

                        gpx_data = {
                            'distance_km': bypass_route['distance_km'],
                            'time_hours': bypass_route['total_time_minutes'] / 60,
                            'elevation_gain_m': bypass_route['elevation_gain_m'],
                            'route_type': 'road',
                            'points': bypass_route['coordinates']
                        }

                        gpx_generator.save_gpx(gpx_data, filepath, bypass_route['name'])
                        gpx_files[f'bypass_{city_name}'] = filename

                except Exception as traffic_error:
                    print(f"Traffic analysis failed: {traffic_error}")
                    print("Continuing without traffic data")
                    result['traffic_error'] = str(traffic_error)

            except Exception as e:
                print(f"Error processing departure_time data: {e}")
                result['departure_time_error'] = str(e)

        result['gpx_files'] = gpx_files
        result['temp_dir'] = temp_dir
        result['metadata'] = {
            'start_coords': {'lat': start['lat'], 'lon': start['lon']},
            'end_coords': {'lat': end['lat'], 'lon': end['lon']},
            'timestamp': datetime.now().isoformat(),
            'rider_profile': rider_profile,
            'departure_time': departure_time_str if departure_time_str else None,
            'data_availability': {
                'wind_data': wind_data_available,
                'traffic_data': traffic_data_available
            }
        }

        return jsonify(result)

    except Exception as e:
        import traceback
        return jsonify({
            'error': str(e),
            'traceback': traceback.format_exc()
        }), 500


if __name__ == '__main__':
    port = int(os.getenv('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=True)
