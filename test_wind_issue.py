"""
Test wind calculation for user's specific route
"""
import requests
import json

url = "http://localhost:5001/route/brouter"

request_data = {
    "start": {"lat": 48.228764, "lon": 16.347252},
    "end": {"lat": 48.488323, "lon": 15.434066},
    "rider_profile": {
        "rider_weight_kg": 58,
        "bike_weight_kg": 10,
        "ftp_watts": 210
    },
    "departure_time": "2026-03-13T12:00:00"
}

print("Sending request to:", url)
print("Departure time:", request_data['departure_time'])
print()

try:
    response = requests.post(url, json=request_data, timeout=120)

    if response.status_code == 200:
        data = response.json()

        print("=" * 80)
        print("DATA AVAILABILITY")
        print("=" * 80)
        availability = data.get('metadata', {}).get('data_availability', {})
        print(f"Wind Data: {'✓ AVAILABLE' if availability.get('wind_data') else '✗ NOT AVAILABLE'}")
        print(f"Traffic Data: {'✓ AVAILABLE' if availability.get('traffic_data') else '✗ NOT AVAILABLE'}")

        print("\n" + "=" * 80)
        print("WIND ANALYSIS")
        print("=" * 80)
        if 'wind_analysis' in data:
            wind = data['wind_analysis']
            print(f"Summary: {wind.get('wind_summary')}")
            print(f"Impact: {wind.get('wind_impact_minutes'):+.1f} minutes")
            print(f"Time without wind: {wind.get('time_without_wind_minutes'):.0f} min")
            print(f"Time with wind: {wind.get('time_with_wind_minutes'):.0f} min")
            print(f"\nWind samples collected: {len(wind.get('wind_samples', []))}")

            # Show first few wind samples
            for i, sample in enumerate(wind.get('wind_samples', [])[:3]):
                print(f"  Sample {i+1}: {sample['wind_speed_kmh']:.1f} km/h from {sample['wind_direction_deg']:.0f}° @ {sample['distance_km']:.0f}km")
        else:
            print("NO wind_analysis in response!")

        # Check for errors
        if 'wind_error' in data:
            print(f"\n⚠️ Wind Error: {data['wind_error']}")
        if 'departure_time_error' in data:
            print(f"\n⚠️ Departure Time Error: {data['departure_time_error']}")

        print("\n" + "=" * 80)
        print("ROUTE INFO")
        print("=" * 80)
        if data.get('routes'):
            route = data['routes'][0]
            print(f"Distance: {route['distance_km']:.1f} km")
            print(f"Time: {route['physics_time_minutes']:.0f} min")
            if 'physics_time_with_wind_minutes' in route:
                print(f"Time with wind: {route['physics_time_with_wind_minutes']:.0f} min")

    else:
        print(f"Error: HTTP {response.status_code}")
        print(response.text)

except Exception as e:
    print(f"Request failed: {e}")
    import traceback
    traceback.print_exc()
