"""
Test script to demonstrate API fallback behavior
Shows how wind/traffic availability is communicated to the user
"""

import requests
import json
from datetime import datetime

API_URL = "http://localhost:5001/route/brouter"

# Vienna test route
test_request = {
    "start": {"lat": 48.228764, "lon": 16.347252},
    "end": {"lat": 48.488323, "lon": 15.434066},
    "rider_profile": {
        "rider_weight_kg": 58,
        "bike_weight_kg": 10,
        "ftp_watts": 210,
        "sustained_power_pct": 0.75,
        "position": "hoods"
    },
    "departure_time": "2026-03-13T08:00:00"
}

print("=" * 80)
print("TESTING API FALLBACK BEHAVIOR")
print("=" * 80)
print("\nSending request to:", API_URL)
print("Departure time:", test_request['departure_time'])
print("\nThis will show how the system handles wind/traffic availability...\n")

try:
    response = requests.post(API_URL, json=test_request, timeout=120)

    if response.status_code == 200:
        data = response.json()

        print("=" * 80)
        print("RESPONSE RECEIVED")
        print("=" * 80)

        # Show metadata with data availability
        metadata = data.get('metadata', {})
        data_availability = metadata.get('data_availability', {})

        print("\n📊 DATA AVAILABILITY STATUS:")
        print("-" * 80)
        wind_available = data_availability.get('wind_data', False)
        traffic_available = data_availability.get('traffic_data', False)

        print(f"  Wind Data:    {'✓ AVAILABLE' if wind_available else '✗ NOT AVAILABLE'}")
        print(f"  Traffic Data: {'✓ AVAILABLE' if traffic_available else '✗ NOT AVAILABLE'}")

        # Show wind analysis if available
        if 'wind_analysis' in data:
            print("\n🌬️  WIND ANALYSIS:")
            print("-" * 80)
            wind = data['wind_analysis']
            print(f"  Summary: {wind['wind_summary']}")
            print(f"  Impact: {wind['wind_impact_minutes']:+.1f} minutes")
            print(f"  Time without wind: {wind['time_without_wind_minutes']:.0f} min")
            print(f"  Time with wind: {wind['time_with_wind_minutes']:.0f} min")
            print(f"\n  Wind samples along route:")
            for sample in wind.get('wind_samples', [])[:5]:  # Show first 5
                print(f"    @ {sample['distance_km']:.0f}km: {sample['wind_speed_kmh']:.1f} km/h from {sample['wind_direction_deg']:.0f}°")
        else:
            print("\n🌬️  WIND ANALYSIS:")
            print("-" * 80)
            print("  Wind data not available - route calculated without wind impact")

        # Show traffic analysis if available
        if 'traffic_analysis' in data:
            traffic = data['traffic_analysis']

            if traffic.get('traffic_data_available', False):
                print("\n🚦 TRAFFIC ANALYSIS:")
                print("-" * 80)
                direct = traffic['direct_route']
                print(f"  Direct route time: {direct['total_time_minutes']:.0f} min")
                print(f"  Traffic delay: +{direct['traffic_delay_minutes']:.0f} min")
                print(f"  Recommendation: {traffic['recommendation']}")

                if traffic['rush_hour_cities']:
                    print(f"\n  Rush hour cities detected:")
                    for city in traffic['rush_hour_cities']:
                        print(f"    - {city['name']}: {city['estimated_delay_minutes']} min delay")

                if traffic['bypass_routes']:
                    print(f"\n  Bypass routes available: {len(traffic['bypass_routes'])}")
                    for bypass in traffic['bypass_routes']:
                        print(f"    - {bypass['name']}: saves {bypass['time_saved_vs_direct_minutes']:.0f} min")
            else:
                print("\n🚦 TRAFFIC ANALYSIS:")
                print("-" * 80)
                print("  Traffic data not available - route calculated without traffic delays")
        else:
            print("\n🚦 TRAFFIC ANALYSIS:")
            print("-" * 80)
            print("  Traffic analysis not performed (no departure time or analysis failed)")

        # Show basic route info
        print("\n🛣️  BASIC ROUTE INFO:")
        print("-" * 80)
        routes = data.get('routes', [])
        if routes:
            fastest = routes[0]
            print(f"  Route: {fastest['name']}")
            print(f"  Distance: {fastest['distance_km']:.1f} km")
            print(f"  Base time (physics): {fastest['physics_time_minutes']:.0f} min")
            print(f"  Average speed: {fastest['avg_speed_kmh']:.1f} km/h")
            print(f"  Elevation gain: {fastest['elevation_gain_m']:.0f} m")

        # Show any errors
        if 'wind_error' in data:
            print(f"\n⚠️  Wind Error: {data['wind_error']}")
        if 'traffic_error' in data:
            print(f"\n⚠️  Traffic Error: {data['traffic_error']}")
        if 'departure_time_error' in data:
            print(f"\n⚠️  Departure Time Error: {data['departure_time_error']}")

        print("\n" + "=" * 80)
        print("KEY TAKEAWAYS:")
        print("=" * 80)
        print("1. metadata.data_availability shows which data sources are working")
        print("2. Wind/traffic sections show 'not available' messages if APIs fail")
        print("3. Route is ALWAYS calculated - even if wind/traffic fail")
        print("4. User can see exactly what data was used in the calculation")

    else:
        print(f"Error: HTTP {response.status_code}")
        print(response.text)

except requests.exceptions.ConnectionError:
    print("\n❌ ERROR: Could not connect to server")
    print("Please make sure the server is running:")
    print("  python app.py")
    print("\nThen run this test again:")
    print("  python test_api_fallbacks.py")

except Exception as e:
    print(f"\n❌ ERROR: {e}")
    import traceback
    traceback.print_exc()

print("\n" + "=" * 80)
