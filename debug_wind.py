"""
Debug wind calculation step by step
"""
from datetime import datetime
from physics_model import CyclingPhysicsModel
from brouter_client import BRouterClient
from wind_manager import WindManager
import os
from dotenv import load_dotenv

load_dotenv()

# Vienna route
start_lat, start_lon = 48.228764, 16.347252
end_lat, end_lon = 48.488323, 15.434066
departure_time = datetime(2026, 3, 13, 12, 0, 0)

# Initialize
rider_profile = {
    'rider_weight_kg': 58,
    'bike_weight_kg': 10,
    'ftp_watts': 210,
    'sustained_power_pct': 0.75,
    'position': 'hoods'
}

physics_model = CyclingPhysicsModel(rider_profile)
brouter = BRouterClient()
wind_mgr = WindManager(os.getenv('WINDY_API_KEY'))

print("=" * 80)
print("STEP 1: Get route from BRouter")
print("=" * 80)
route_data = brouter.get_route(start_lat, start_lon, end_lat, end_lon, 'fastbike')
if route_data:
    print("✓ Route fetched successfully")
else:
    print("✗ Route fetch failed")
    exit(1)

print("\n" + "=" * 80)
print("STEP 2: Parse route segments")
print("=" * 80)
segments = brouter.parse_route_segments(route_data, segment_length_m=1000)
print(f"Number of segments: {len(segments)}")
print(f"First segment: {segments[0]}")
print(f"First segment keys: {segments[0].keys()}")

print("\n" + "=" * 80)
print("STEP 3: Get wind samples")
print("=" * 80)
summary = brouter.get_route_summary(route_data)
coordinates = summary['coordinates']
print(f"Route has {len(coordinates)} coordinates")

wind_samples = wind_mgr.sample_route_wind(coordinates, departure_time, sample_interval_km=20)
print(f"Wind samples collected: {len(wind_samples)}")
for i, sample in enumerate(wind_samples[:3]):
    print(f"  Sample {i+1}: {sample}")

print("\n" + "=" * 80)
print("STEP 4: Calculate time WITHOUT wind")
print("=" * 80)
result_no_wind = physics_model.calculate_route_time(segments, surface_type='road')
print(f"Total time: {result_no_wind['total_time_minutes']:.1f} min")
print(f"Total distance: {result_no_wind['total_distance_km']:.1f} km")

print("\n" + "=" * 80)
print("STEP 5: Calculate time WITH wind")
print("=" * 80)
result_with_wind = physics_model.calculate_route_time_with_wind(segments, wind_samples, surface_type='road')
print(f"Result keys: {result_with_wind.keys()}")
print(f"Total time: {result_with_wind['total_time_minutes']:.1f} min")
print(f"Total distance: {result_with_wind['total_distance_km']:.1f} km")
print(f"Wind impact: {result_with_wind['wind_impact_minutes']:+.1f} min")
print(f"Wind summary: {result_with_wind['wind_summary']}")

print("\n" + "=" * 80)
print("STEP 6: Check first few segments")
print("=" * 80)
for i, seg_detail in enumerate(result_with_wind['segments_detail'][:3]):
    print(f"Segment {i+1}:")
    print(f"  Distance: {seg_detail['distance_km']:.3f} km")
    print(f"  Time: {seg_detail['time_seconds']:.1f} s")
    print(f"  Speed: {seg_detail['speed_kmh']:.1f} km/h")
    print(f"  Wind speed: {seg_detail.get('wind_speed_kmh', 'N/A')} km/h")
    print(f"  Wind direction: {seg_detail.get('wind_direction_deg', 'N/A')}°")
    print(f"  Heading: {seg_detail.get('heading_deg', 'N/A')}°")
    if 'time_without_wind_seconds' in seg_detail:
        print(f"  Time without wind: {seg_detail['time_without_wind_seconds']:.1f} s")
