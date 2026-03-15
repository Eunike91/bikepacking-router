"""
Test script for BRouter integration
"""

import json
import requests

# Test coordinates (Berlin, short route)
test_data = {
    "start": {"lat": 48.228764, "lon": 16.347252},
    "end": {"lat": 48.488323, "lon": 15.434066},
    "rider_profile": {
        "rider_weight_kg": 58,
        "bike_weight_kg": 10,
        "ftp_watts": 210,
        "sustained_power_pct": 0.75,
        "position": "hoods"
    }
}

print("Testing BRouter endpoint...")
print(f"Route: {test_data['start']} -> {test_data['end']}")
print(f"Rider: {test_data['rider_profile']['rider_weight_kg']}kg, {test_data['rider_profile']['ftp_watts']}W FTP\n")

try:
    response = requests.post(
        'http://localhost:5001/route/brouter',
        json=test_data,
        timeout=60
    )

    if response.status_code == 200:
        result = response.json()

        print("=" * 70)
        print("ROUTE COMPARISON RESULTS")
        print("=" * 70)

        print(f"\nFastest by BRouter: {result['fastest_by_brouter']}")
        print(f"Fastest by Physics: {result['fastest_by_physics']}")
        print(f"\n{result['comparison']['explanation']}")
        print(f"Time difference: {result['comparison']['time_difference_minutes']} minutes\n")

        print("=" * 70)
        print("ALL ROUTES")
        print("=" * 70)

        for route in result['routes']:
            print(f"\n{route['name']}")
            print(f"  Distance: {route['distance_km']} km")
            print(f"  BRouter time: {route['brouter_time']}")
            print(f"  Physics time: {route['physics_time']} (based on your FTP/weight)")
            print(f"  Elevation gain: {route['elevation_gain_m']} m")
            print(f"  Avg speed: {route['avg_speed_kmh']} km/h")
            print(f"  Surface: {route['surface_type']}")

            if route['is_fastest_physics']:
                print(f"  ⭐ FASTEST FOR YOU")

        print("\n" + "=" * 70)
        print(f"GPX files available in: {result['temp_dir']}")
        print("=" * 70)

    else:
        print(f"Error: {response.status_code}")
        print(response.text)

except Exception as e:
    print(f"Error: {e}")
    print("\nMake sure the server is running on port 5001")
    print("Run: python app.py")
