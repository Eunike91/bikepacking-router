"""
Test script for bypass routing with traffic analysis
Tests the Vienna route case (Donaukanal)
"""

from datetime import datetime
from traffic_manager import TrafficManager
from brouter_client import BRouterClient
from physics_model import CyclingPhysicsModel
from bypass_router import BypassRouter

# Vienna area test coordinates (same as before)
start_lat = 48.228764
start_lon = 16.347252
end_lat = 48.488323
end_lon = 15.434066

# Test departure times
test_times = [
    ("08:00 - Morning Rush Hour", datetime(2026, 3, 13, 8, 0)),  # Should trigger bypass
    ("12:00 - Midday", datetime(2026, 3, 13, 12, 0)),  # Should not trigger bypass
]

print("=" * 80)
print("BYPASS ROUTING TEST - Vienna Route")
print("=" * 80)
print(f"\nRoute: Vienna area ({start_lat},{start_lon}) → Northwest ({end_lat},{end_lon})")
print(f"Distance: ~97 km\n")

# Initialize components with user's profile (58kg, 210W FTP)
physics_model = CyclingPhysicsModel({
    'rider_weight_kg': 58,
    'bike_weight_kg': 10,
    'ftp_watts': 210,
    'sustained_power_pct': 0.75,
    'position': 'hoods'
})

traffic_mgr = TrafficManager(tomtom_api_key='')  # No API key needed
bypass_router = BypassRouter()

# Test each departure time
for time_name, departure_time in test_times:
    print("=" * 80)
    print(f"SCENARIO: Departing at {time_name}")
    print("=" * 80)
    print(f"Departure: {departure_time.strftime('%A, %B %d, %Y at %H:%M')}\n")

    try:
        # Get traffic analysis and bypass comparison
        result = bypass_router.compare_routes_with_traffic(
            start_lat, start_lon, end_lat, end_lon,
            departure_time,
            physics_model,
            traffic_mgr
        )

        if 'error' in result:
            print(f"Error: {result['error']}\n")
            continue

        # Display direct route
        direct = result['direct_route']
        print("DIRECT ROUTE:")
        print(f"  Distance: {direct['distance_km']:.1f} km")
        print(f"  Time without traffic: {direct['time_without_traffic_minutes']:.0f} min")
        print(f"  Traffic delay: +{direct['traffic_delay_minutes']:.0f} min")
        print(f"  Total time: {direct['total_time_minutes']:.0f} min")
        print(f"  Elevation gain: {direct['elevation_gain_m']:.0f} m")

        # Display rush hour cities
        if result['rush_hour_cities']:
            print(f"\n  Rush hour cities encountered: {len(result['rush_hour_cities'])}")
            for city in result['rush_hour_cities']:
                print(f"    - {city['name']}: arrive at {city['arrival_time']} ({city['estimated_delay_minutes']} min delay)")

        # Display bypass routes (if any meet threshold)
        print(f"\nBYPASS ROUTES (showing only if <5km longer OR >10min faster):")
        if result['bypass_routes']:
            for bypass in result['bypass_routes']:
                print(f"\n  BYPASS {bypass['city_avoided'].upper()}:")
                print(f"    Distance: {bypass['distance_km']:.1f} km ({bypass['distance_difference_km']:+.1f} km)")
                print(f"    Time without traffic: {bypass['time_without_traffic_minutes']:.0f} min")
                print(f"    Traffic delay: +{bypass['traffic_delay_minutes']:.0f} min")
                print(f"    Total time: {bypass['total_time_minutes']:.0f} min")
                print(f"    Time saved vs direct: {bypass['time_saved_vs_direct_minutes']:+.0f} min")
                print(f"    Elevation gain: {bypass['elevation_gain_m']:.0f} m")
        else:
            print("  None (either no rush hour or bypass doesn't meet threshold)")

        # Display recommendation
        print(f"\n📋 RECOMMENDATION:")
        print(f"  {result['recommendation']}")
        print(f"  Fastest route: {result.get('fastest_route', 'N/A')}")

    except Exception as e:
        print(f"Error during test: {e}")
        import traceback
        traceback.print_exc()

    print()

print("=" * 80)
print("TEST COMPLETE")
print("=" * 80)
print("\nKey Points:")
print("- Bypass routes only shown if <5km longer OR >10min faster")
print("- Donaukanal bike path case: direct route may still be best due to bike paths")
print("- Bypass calculated 20km outside city center, perpendicular to route bearing")
