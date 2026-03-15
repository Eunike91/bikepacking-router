"""
Test script for wind-aware routing
Tests wind data fetching and integration with physics model
"""

from datetime import datetime
from wind_manager import WindManager
from brouter_client import BRouterClient
from physics_model import CyclingPhysicsModel
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Vienna area test coordinates
start_lat = 48.228764
start_lon = 16.347252
end_lat = 48.488323
end_lon = 15.434066

# Test departure time
departure_time = datetime(2026, 3, 13, 8, 0)  # Friday morning

print("=" * 80)
print("WIND-AWARE ROUTING TEST")
print("=" * 80)
print(f"\nRoute: Vienna area ({start_lat},{start_lon}) → Northwest ({end_lat},{end_lon})")
print(f"Departure: {departure_time.strftime('%A, %B %d, %Y at %H:%M')}")
print(f"Distance: ~97 km\n")

# Initialize components
windy_api_key = os.getenv('WINDY_API_KEY', '')
if not windy_api_key:
    print("ERROR: WINDY_API_KEY not found in .env file")
    print("Please add your Windy API key to .env:")
    print("  WINDY_API_KEY=FQdGwG5jETl50PXAm6Q1tsglg2sxKNMg")
    exit(1)

print(f"Using Windy API key: {windy_api_key[:10]}...")

wind_mgr = WindManager(windy_api_key)
brouter = BRouterClient()
physics_model = CyclingPhysicsModel({
    'rider_weight_kg': 58,
    'bike_weight_kg': 10,
    'ftp_watts': 210,
    'sustained_power_pct': 0.75,
    'position': 'hoods'
})

print("\n" + "=" * 80)
print("STEP 1: Fetching route from BRouter")
print("=" * 80)

route_data = brouter.get_route(start_lat, start_lon, end_lat, end_lon, profile='fastbike')

if not route_data:
    print("Error: Could not get route")
    exit(1)

summary = brouter.get_route_summary(route_data)
segments = brouter.parse_route_segments(route_data, segment_length_m=1000)
coordinates = summary['coordinates']

print(f"✓ Route loaded: {summary['distance_km']:.1f} km, {len(segments)} segments")

print("\n" + "=" * 80)
print("STEP 2: Sampling wind data every 20km along route")
print("=" * 80)

wind_samples = wind_mgr.sample_route_wind(
    coordinates,
    departure_time,
    sample_interval_km=20
)

if not wind_samples:
    print("Error: Could not fetch wind data")
    exit(1)

print(f"✓ Wind sampled at {len(wind_samples)} points:\n")
for sample in wind_samples:
    print(f"  @ {sample['distance_km']:.0f}km: "
          f"{sample['wind_speed_kmh']:.1f} km/h from {sample['wind_direction_deg']:.0f}° "
          f"(forecast time: {sample['forecast_time'].strftime('%H:%M')})")

print("\n" + "=" * 80)
print("STEP 3: Calculating route time WITHOUT wind")
print("=" * 80)

result_no_wind = physics_model.calculate_route_time(segments, surface_type='road')

print(f"Distance: {result_no_wind['total_distance_km']:.1f} km")
print(f"Time: {result_no_wind['total_time_formatted']}")
print(f"Average speed: {result_no_wind['avg_speed_kmh']:.1f} km/h")

print("\n" + "=" * 80)
print("STEP 4: Calculating route time WITH wind")
print("=" * 80)

result_with_wind = physics_model.calculate_route_time_with_wind(
    segments,
    wind_samples,
    surface_type='road'
)

print(f"Distance: {result_with_wind['total_distance_km']:.1f} km")
print(f"Time: {result_with_wind['total_time_formatted']}")
print(f"Average speed: {result_with_wind['avg_speed_kmh']:.1f} km/h")
print(f"\n{result_with_wind['wind_summary']}")

print("\n" + "=" * 80)
print("COMPARISON")
print("=" * 80)

time_diff_minutes = result_with_wind['total_time_minutes'] - result_no_wind['total_time_minutes']
speed_diff = result_with_wind['avg_speed_kmh'] - result_no_wind['avg_speed_kmh']

print(f"Time difference: {time_diff_minutes:+.1f} minutes")
print(f"Speed difference: {speed_diff:+.1f} km/h")

if time_diff_minutes > 0:
    print(f"\n⚠️  Headwind slows you down by {time_diff_minutes:.0f} minutes")
elif time_diff_minutes < 0:
    print(f"\n✓ Tailwind speeds you up by {abs(time_diff_minutes):.0f} minutes")
else:
    print(f"\n→ Crosswinds - minimal impact")

print("\n" + "=" * 80)
print("TEST COMPLETE")
print("=" * 80)
print("\nKey Features:")
print("- Wind sampled every 20km (configurable)")
print("- Wind interpolated for each 1km segment")
print("- Physics model accounts for headwind/tailwind/crosswind")
print("- Shows total time impact and human-readable summary")
