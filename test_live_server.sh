#!/bin/bash
curl -X POST http://localhost:5001/route/brouter \
  -H "Content-Type: application/json" \
  -d '{
    "start": {"lat": 48.228764, "lon": 16.347252},
    "end": {"lat": 48.488323, "lon": 15.434066},
    "rider_profile": {
      "rider_weight_kg": 58,
      "bike_weight_kg": 10,
      "ftp_watts": 210
    },
    "departure_time": "2026-03-13T12:00:00"
  }' 2>/dev/null | python3 -c "
import sys, json
try:
    data = json.load(sys.stdin)
    wind = data.get('wind_analysis', {})
    print('Wind Summary:', wind.get('wind_summary', 'NOT FOUND'))
    print('Wind Impact:', wind.get('wind_impact_minutes', 'NOT FOUND'), 'minutes')
    print('Time with wind:', wind.get('time_with_wind_minutes', 'NOT FOUND'), 'min')
    print('Time without wind:', wind.get('time_without_wind_minutes', 'NOT FOUND'), 'min')
except Exception as e:
    print('Error:', e)
"
