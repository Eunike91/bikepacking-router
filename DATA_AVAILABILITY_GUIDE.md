# Data Availability Guide

## How the System Shows Wind/Traffic Availability

The API always includes a `data_availability` section in the response metadata that shows which data sources were successfully used.

---

## Response Format

### Location in JSON Response

```json
{
  "routes": [...],
  "metadata": {
    "start_coords": {...},
    "end_coords": {...},
    "departure_time": "2026-03-13T08:00:00",
    "data_availability": {
      "wind_data": true,      // ← Shows if wind data was available
      "traffic_data": true    // ← Shows if traffic data was available
    }
  }
}
```

---

## Scenario 1: ALL DATA AVAILABLE ✅

**Request:**
```json
{
  "start": {"lat": 48.228764, "lon": 16.347252},
  "end": {"lat": 48.488323, "lon": 15.434066},
  "rider_profile": {
    "rider_weight_kg": 58,
    "bike_weight_kg": 10,
    "ftp_watts": 210
  },
  "departure_time": "2026-03-13T08:00:00"
}
```

**Response includes:**

```json
{
  "routes": [...],

  "wind_analysis": {
    "wind_summary": "Tailwind saves ~11 minutes",
    "wind_impact_minutes": -10.6,
    "time_with_wind_minutes": 196,
    "time_without_wind_minutes": 207,
    "wind_samples": [
      {"distance_km": 0, "wind_speed_kmh": 13.2, "wind_direction_deg": 258},
      {"distance_km": 20, "wind_speed_kmh": 21.8, "wind_direction_deg": 63},
      ...
    ]
  },

  "traffic_analysis": {
    "traffic_data_available": true,
    "direct_route": {
      "total_time_minutes": 222,
      "traffic_delay_minutes": 15
    },
    "rush_hour_cities": [
      {"name": "Vienna", "estimated_delay_minutes": 15}
    ],
    "bypass_routes": [...],
    "recommendation": "Rush hour traffic detected..."
  },

  "metadata": {
    "data_availability": {
      "wind_data": true,     // ✓
      "traffic_data": true   // ✓
    }
  }
}
```

**Console output:**
```
Fetching wind data for route...
✓ Wind data sampled at 5 points
Analyzing traffic...
✓ Traffic analysis complete
```

---

## Scenario 2: WIND API FAILS, TRAFFIC WORKS ⚠️

**Response includes:**

```json
{
  "routes": [...],

  // NO wind_analysis section

  "traffic_analysis": {
    "traffic_data_available": true,
    "direct_route": {...},
    "rush_hour_cities": [...]
  },

  "metadata": {
    "data_availability": {
      "wind_data": false,    // ✗ Wind failed
      "traffic_data": true   // ✓ Traffic worked
    }
  }
}
```

**Console output:**
```
Fetching wind data for route...
Wind API unavailable - continuing without wind data
Analyzing traffic...
✓ Traffic analysis complete
```

---

## Scenario 3: TRAFFIC FAILS, WIND WORKS ⚠️

**Response includes:**

```json
{
  "routes": [...],

  "wind_analysis": {
    "wind_summary": "Tailwind saves ~11 minutes",
    ...
  },

  "traffic_analysis": {
    "traffic_data_available": false,  // ← Shows traffic failed
    "direct_route": {
      "total_time_minutes": 207,
      "traffic_delay_minutes": 0       // ← No delays (data unavailable)
    },
    "rush_hour_cities": [],             // ← Empty
    "bypass_routes": []
  },

  "metadata": {
    "data_availability": {
      "wind_data": true,       // ✓ Wind worked
      "traffic_data": false    // ✗ Traffic failed
    }
  }
}
```

**Console output:**
```
Fetching wind data for route...
✓ Wind data sampled at 5 points
Analyzing traffic...
Traffic data unavailable - continuing without traffic analysis
```

---

## Scenario 4: BOTH APIs FAIL ❌

**Response includes:**

```json
{
  "routes": [
    {
      "name": "Fastest (Road)",
      "distance_km": 97.4,
      "physics_time_minutes": 207,  // ← Base physics calculation only
      "elevation_gain_m": 528
    }
  ],

  // NO wind_analysis section

  "traffic_analysis": {
    "traffic_data_available": false,
    "direct_route": {
      "total_time_minutes": 207,     // ← Same as physics time
      "traffic_delay_minutes": 0
    },
    "rush_hour_cities": [],
    "bypass_routes": []
  },

  "metadata": {
    "data_availability": {
      "wind_data": false,    // ✗ Wind failed
      "traffic_data": false  // ✗ Traffic failed
    }
  }
}
```

**Console output:**
```
Fetching wind data for route...
Wind API unavailable - continuing without wind data
Analyzing traffic...
Traffic data unavailable - continuing without traffic analysis
```

---

## Scenario 5: NO DEPARTURE TIME (No wind/traffic requested)

**Request:**
```json
{
  "start": {"lat": 48.228764, "lon": 16.347252},
  "end": {"lat": 48.488323, "lon": 15.434066},
  "rider_profile": {...}
  // NO departure_time
}
```

**Response includes:**

```json
{
  "routes": [
    {
      "name": "Fastest (Road)",
      "physics_time_minutes": 207
    }
  ],

  // NO wind_analysis section
  // NO traffic_analysis section

  "metadata": {
    "departure_time": null,
    "data_availability": {
      "wind_data": false,
      "traffic_data": false
    }
  }
}
```

---

## How to Check Data Availability in Your Code

### JavaScript/Frontend:
```javascript
const response = await fetch('/route/brouter', {...});
const data = await response.json();

// Check what data is available
if (data.metadata.data_availability.wind_data) {
  console.log("Wind data:", data.wind_analysis.wind_summary);
} else {
  console.log("Wind data not available");
}

if (data.metadata.data_availability.traffic_data) {
  console.log("Traffic:", data.traffic_analysis.recommendation);
} else {
  console.log("Traffic data not available");
}
```

### Python:
```python
response = requests.post('/route/brouter', json={...})
data = response.json()

# Check availability
wind_available = data['metadata']['data_availability']['wind_data']
traffic_available = data['metadata']['data_availability']['traffic_data']

if wind_available:
    print(f"Wind impact: {data['wind_analysis']['wind_summary']}")
else:
    print("Wind data not available - using base calculations")

if traffic_available:
    print(f"Traffic: {data['traffic_analysis']['recommendation']}")
else:
    print("Traffic data not available - no delays added")
```

---

## Error Messages in Response

If APIs fail, additional error fields may appear:

```json
{
  "routes": [...],
  "wind_error": "Error fetching wind data: Connection timeout",
  "traffic_error": "Traffic analysis failed: ...",
  "metadata": {
    "data_availability": {
      "wind_data": false,
      "traffic_data": false
    }
  }
}
```

---

## Summary

✅ **Always check `metadata.data_availability`** to see what data was used

✅ **Route is ALWAYS calculated** - even if wind/traffic fail

✅ **Presence of sections indicates success:**
- `wind_analysis` exists → Wind data was used
- `traffic_analysis.traffic_data_available: true` → Traffic data was used

✅ **Console logs show real-time status** during calculation

✅ **Users always get a valid route** - with whatever data is available
