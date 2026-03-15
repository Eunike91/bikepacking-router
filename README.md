# Bikepacking Route Optimizer

Physics-based route planning server for bikepacking races. Generates optimized cycling routes considering:
- Your personal rider profile (weight, FTP/power output)
- Wind conditions (headwind/tailwind impact)
- Traffic in urban areas
- Surface types (road vs gravel vs hike-a-bike)
- Realistic time estimates based on cycling physics

## Features

- **Physics-based speed calculations**: Uses your actual FTP watts and weight to calculate realistic speeds
- **Wind-aware routing**: Fetches real-time wind data and factors headwind/tailwind into time estimates
- **Traffic considerations**: GraphHopper routing considers traffic conditions
- **Surface comparison**: Compares road routes vs shorter gravel/hike alternatives
- **Configurable thresholds**: Only shows alternatives if they save significant time/distance
- **GPX output**: Direct import to Strava, Komoot, or any GPS device

## Quick Start

### 1. Get API Keys (Free)

**GraphHopper** (routing):
- Sign up at https://graphhopper.com/
- Free tier: 500 requests/day
- Get API key from dashboard

**OpenWeatherMap** (wind data):
- Sign up at https://openweathermap.org/api
- Free tier: 1,000 requests/day
- Get API key from dashboard

### 2. Install

```bash
cd bikepacking-router
pip install -r requirements.txt
```

### 3. Configure

```bash
cp .env.example .env
# Edit .env and add your API keys
```

### 4. Run Server

```bash
python app.py
```

Server runs on `http://localhost:5000`

## Usage

### Simple API Call

Minimal request with defaults:

```bash
curl -X POST http://localhost:5000/route/simple \
  -H "Content-Type: application/json" \
  -d '{
    "start": {"lat": 48.8566, "lon": 2.3522},
    "end": {"lat": 48.8584, "lon": 2.2945},
    "ftp": 250,
    "weight": 75
  }'
```

### Full API Call with Custom Parameters

```bash
curl -X POST http://localhost:5000/route \
  -H "Content-Type: application/json" \
  -d '{
    "start": {"lat": 48.8566, "lon": 2.3522},
    "end": {"lat": 48.8584, "lon": 2.2945},
    "rider_profile": {
      "rider_weight_kg": 75,
      "bike_weight_kg": 12,
      "ftp_watts": 250,
      "sustained_power_pct": 0.75,
      "position": "hoods"
    },
    "thresholds": {
      "distance_saved_km": 20,
      "time_saved_min": 45
    },
    "output_format": "json"
  }'
```

### Parameters Explained

**Rider Profile:**
- `rider_weight_kg`: Your body weight in kg
- `bike_weight_kg`: Bike + gear weight in kg
- `ftp_watts`: Your Functional Threshold Power (FTP) in watts
  - If unknown: ~2.5 W/kg for recreational, ~3.5 W/kg for fit cyclist, ~4+ W/kg for racer
  - Example: 75kg rider at 3 W/kg = 225 watts FTP
- `sustained_power_pct`: What % of FTP you can hold for long rides (default: 0.75 = 75%)
- `position`: Riding position - affects aerodynamics
  - `drops`: Racing position (most aero)
  - `hoods`: Standard road position (default)
  - `tops`: Relaxed position
  - `upright`: Touring/commuting position

**Thresholds:**
- `distance_saved_km`: Show alternative route only if it saves at least this many km (default: 20)
- `time_saved_min`: Show alternative route only if it saves at least this many minutes (default: 45)

**Output Format:**
- `json`: Returns JSON with route data and GPX file paths
- `gpx`: Returns ZIP file with GPX files ready to download

### Response Format

```json
{
  "recommended_route": {
    "distance_km": 45.2,
    "time_hours": 2.3,
    "time_minutes": 138,
    "elevation_gain_m": 450,
    "avg_speed_kmh": 19.6,
    "route_type": "road",
    "surface_breakdown": {"paved": 95, "gravel": 5},
    "wind_impact": "Light headwind (12 km/h), moderate impact"
  },
  "alternatives": [
    {
      "distance_km": 25.5,
      "time_hours": 1.5,
      "time_minutes": 90,
      "elevation_gain_m": 380,
      "avg_speed_kmh": 17.0,
      "route_type": "mixed",
      "surface_breakdown": {"paved": 60, "gravel": 30, "path": 10},
      "savings": {
        "distance_km": 19.7,
        "time_minutes": 48
      }
    }
  ],
  "gpx_files": ["route_road.gpx", "route_alternative.gpx"]
}
```

### Download GPX Files

**Option 1: Get ZIP with all routes**
```bash
curl -X POST http://localhost:5000/route \
  -H "Content-Type: application/json" \
  -d '{"start": {...}, "end": {...}, "rider_profile": {...}, "output_format": "gpx"}' \
  -o routes.zip
```

**Option 2: Download individual files**
After getting JSON response with `temp_dir`:
```bash
curl "http://localhost:5000/download/route_road.gpx?temp_dir=/tmp/xyz" -o route_road.gpx
```

## Mobile Usage During Race

### Option 1: Deploy Server to Cloud

Deploy to free tier services:
- **Render.com**: Free tier available
- **Railway.app**: Free tier with $5 credit
- **Fly.io**: Free tier available

Then call API from your phone using curl or HTTP request app.

### Option 2: Run Locally, Expose via Tunnel

```bash
# Install ngrok
brew install ngrok

# Run server
python app.py

# In another terminal, expose it
ngrok http 5000
```

Now call the ngrok URL from your phone.

### Option 3: Pre-calculate Waypoints

If you know waypoint coordinates in advance, pre-calculate all routes and save GPX files.

## Import GPX to Strava/Komoot

### Strava
1. Open Strava app or website
2. Click "Upload Activity" → "File"
3. Select the GPX file
4. Choose "Route" instead of "Activity"
5. Route appears in your routes library

### Komoot
1. Open Komoot app or website
2. Go to "Planned Tours"
3. Click "Import file"
4. Select GPX file
5. Route appears ready to navigate

### Garmin/Wahoo
- Copy GPX file to device via USB
- File appears in device's routes/courses

## Physics Model Explanation

The system uses cycling physics equations to calculate realistic speeds:

**Power Balance Equation:**
```
Power = Air Resistance + Rolling Resistance + Gravity
```

**Air Resistance:**
- Affected by: Speed, wind, riding position (CdA)
- Headwind significantly reduces speed
- Tailwind provides speed boost

**Rolling Resistance:**
- Road surface: 0.004 (fast)
- Gravel: 0.015 (slow)
- Unpaved track: 0.020 (very slow)

**Gravity:**
- Calculated from gradient and total weight (you + bike + gear)
- Your power/weight ratio determines climbing speed

This is why the same route takes different times for different riders!

## Troubleshooting

**"Could not calculate route" error:**
- Check API keys in `.env`
- Verify coordinates are valid (lat/lon format)
- Check API quota limits

**Routes seem too slow/fast:**
- Verify your FTP watts is accurate
- Adjust `sustained_power_pct` (0.65-0.80 typical)
- Check bike weight includes gear/bags

**No alternative route shown:**
- Adjust thresholds to lower values
- Road route might already be optimal
- Try different start/end coordinates

**Wind data not updating:**
- OpenWeatherMap API key required
- Free tier has slight delay (not real-time)

## API Endpoints

- `GET /health` - Health check, shows API status
- `POST /route` - Full route calculation
- `POST /route/simple` - Simplified with defaults
- `GET /download/<filename>` - Download GPX file

## Example: Race Scenario

You're at checkpoint 1 (48.8566, 2.3522) and receive checkpoint 2 coordinates (48.8584, 2.2945).

You know:
- Your FTP: 240 watts
- Your weight: 72 kg
- Bike + gear: 14 kg
- You can hold ~75% FTP for hours

Quick request from phone:
```bash
curl -X POST https://your-server.com/route/simple \
  -H "Content-Type: application/json" \
  -d '{
    "start": {"lat": 48.8566, "lon": 2.3522},
    "end": {"lat": 48.8584, "lon": 2.2945},
    "ftp": 240,
    "weight": 72,
    "bike_weight": 14,
    "output_format": "gpx"
  }' -o routes.zip
```

Extract `route_road.gpx`, import to Strava/Komoot, start riding!

If an alternative saves 20+km or 45+min, you'll also get `route_alternative.gpx` to evaluate the gravel/hike sections.

## License

MIT

## Contributing

Issues and PRs welcome!
