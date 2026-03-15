"""
Wind Manager
Fetches wind forecasts from Windy.com API and applies to route segments
"""

import requests
from datetime import datetime
from typing import Dict, List, Optional, Tuple
import math
import time


class WindManager:
    """Manages wind data fetching and application to routes"""

    def __init__(self, windy_api_key: str):
        self.api_key = windy_api_key
        self.base_url = "https://api.windy.com/api/point-forecast/v2"

    def fetch_wind_forecast(self, lat: float, lon: float, forecast_time: datetime) -> Optional[Dict]:
        """
        Fetch wind forecast for a specific point and time from Windy API

        Args:
            lat, lon: Coordinates
            forecast_time: When to get forecast for

        Returns:
            {
                'wind_speed_kmh': float,
                'wind_direction_deg': float,  # Direction wind is coming FROM (meteorological convention)
                'wind_gust_kmh': float
            }
        """
        try:
            payload = {
                "lat": round(lat, 2),  # Windy rounds to 2 decimals
                "lon": round(lon, 2),
                "model": "gfs",  # Global Forecast System
                "parameters": ["wind", "windGust"],
                "levels": ["surface"],
                "key": self.api_key
            }

            headers = {
                "Content-Type": "application/json"
            }

            response = requests.post(self.base_url, json=payload, headers=headers, timeout=10)

            if response.status_code == 200:
                data = response.json()

                # Windy API returns arrays of forecasts at different times
                # Format: { "ts": [...], "wind_u-surface": [...], "wind_v-surface": [...], "gust-surface": [...] }
                if 'ts' in data and 'wind_u-surface' in data and 'wind_v-surface' in data:
                    timestamps = data['ts']
                    wind_u = data['wind_u-surface']  # East-west component (m/s)
                    wind_v = data['wind_v-surface']  # North-south component (m/s)

                    # Find closest timestamp
                    forecast_timestamp = int(forecast_time.timestamp() * 1000)  # Windy uses milliseconds
                    closest_idx = min(range(len(timestamps)),
                                    key=lambda i: abs(timestamps[i] - forecast_timestamp))

                    u = wind_u[closest_idx]
                    v = wind_v[closest_idx]

                    # Calculate wind speed (m/s to km/h)
                    wind_speed_ms = math.sqrt(u**2 + v**2)
                    wind_speed_kmh = wind_speed_ms * 3.6

                    # Calculate wind direction (meteorological: direction wind comes FROM)
                    wind_direction_deg = (math.degrees(math.atan2(u, v)) + 180) % 360

                    # Get gust if available
                    gust_kmh = 0
                    if 'windGust-surface' in data:
                        gust_ms = data['windGust-surface'][closest_idx]
                        gust_kmh = gust_ms * 3.6

                    return {
                        'wind_speed_kmh': wind_speed_kmh,
                        'wind_direction_deg': wind_direction_deg,
                        'wind_gust_kmh': gust_kmh,
                        'timestamp': timestamps[closest_idx]
                    }

            else:
                print(f"Windy API error: {response.status_code} - {response.text}")
                return None

        except Exception as e:
            print(f"Error fetching wind data: {e}")
            import traceback
            traceback.print_exc()
            return None

    def sample_route_wind(self,
                         route_coordinates: List[List[float]],
                         departure_time: datetime,
                         sample_interval_km: float = 20) -> List[Dict]:
        """
        Sample wind data along route at specified intervals

        Args:
            route_coordinates: List of [lon, lat, ele] from BRouter
            departure_time: When ride starts
            sample_interval_km: How often to sample wind (default 20km)

        Returns:
            List of wind samples with distance along route (empty list if API unavailable):
            [{
                'distance_km': float,
                'lat': float,
                'lon': float,
                'wind_speed_kmh': float,
                'wind_direction_deg': float,
                'forecast_time': datetime
            }, ...]
        """
        samples = []
        accumulated_distance = 0

        try:
            # Always sample at start
            start_coord = route_coordinates[0]
            wind_data = self.fetch_wind_forecast(start_coord[1], start_coord[0], departure_time)

            if wind_data:
                samples.append({
                    'distance_km': 0,
                    'lat': start_coord[1],
                    'lon': start_coord[0],
                    'wind_speed_kmh': wind_data['wind_speed_kmh'],
                    'wind_direction_deg': wind_data['wind_direction_deg'],
                    'wind_gust_kmh': wind_data['wind_gust_kmh'],
                    'forecast_time': departure_time
                })
                time.sleep(0.5)  # Small delay to avoid API rate limiting
            else:
                # If first sample fails, return empty list (API likely unavailable)
                print("Wind API unavailable - continuing without wind data")
                return []

            last_sample_distance = 0

            # Sample along route
            for i in range(1, len(route_coordinates)):
                coord1 = route_coordinates[i-1]
                coord2 = route_coordinates[i]

                dist = self._haversine_distance(coord1[1], coord1[0], coord2[1], coord2[0])
                accumulated_distance += dist

                # Sample when we've traveled sample_interval_km since last sample
                if accumulated_distance - last_sample_distance >= sample_interval_km:
                    # Estimate time at this point (rough estimate based on avg speed 25 km/h)
                    time_hours = accumulated_distance / 25
                    forecast_time = departure_time + timedelta(hours=time_hours)

                    wind_data = self.fetch_wind_forecast(coord2[1], coord2[0], forecast_time)

                    if wind_data:
                        samples.append({
                            'distance_km': accumulated_distance,
                            'lat': coord2[1],
                            'lon': coord2[0],
                            'wind_speed_kmh': wind_data['wind_speed_kmh'],
                            'wind_direction_deg': wind_data['wind_direction_deg'],
                            'wind_gust_kmh': wind_data['wind_gust_kmh'],
                            'forecast_time': forecast_time
                        })

                        last_sample_distance = accumulated_distance
                        time.sleep(0.5)  # Small delay to avoid API rate limiting

        except Exception as e:
            print(f"Error sampling wind data: {e}")
            print("Continuing without wind data")
            return []

        return samples

    def interpolate_wind_for_segment(self,
                                    segment_distance_km: float,
                                    wind_samples: List[Dict]) -> Dict:
        """
        Interpolate wind data for a segment based on nearby samples

        Args:
            segment_distance_km: Distance along route for this segment
            wind_samples: Wind samples from sample_route_wind

        Returns:
            Interpolated wind data dict
        """
        if not wind_samples:
            return {'wind_speed_kmh': 0, 'wind_direction_deg': 0}

        # Find samples before and after this segment
        before_sample = wind_samples[0]
        after_sample = wind_samples[-1]

        for i in range(len(wind_samples)):
            if wind_samples[i]['distance_km'] <= segment_distance_km:
                before_sample = wind_samples[i]
            if wind_samples[i]['distance_km'] >= segment_distance_km:
                after_sample = wind_samples[i]
                break

        # If at exact sample point, return that sample
        if before_sample == after_sample:
            return {
                'wind_speed_kmh': before_sample['wind_speed_kmh'],
                'wind_direction_deg': before_sample['wind_direction_deg']
            }

        # Linear interpolation between samples
        distance_range = after_sample['distance_km'] - before_sample['distance_km']
        if distance_range == 0:
            return {
                'wind_speed_kmh': before_sample['wind_speed_kmh'],
                'wind_direction_deg': before_sample['wind_direction_deg']
            }

        weight = (segment_distance_km - before_sample['distance_km']) / distance_range

        # Interpolate speed (simple linear)
        wind_speed = before_sample['wind_speed_kmh'] * (1 - weight) + after_sample['wind_speed_kmh'] * weight

        # Interpolate direction (circular interpolation for angles)
        dir1 = math.radians(before_sample['wind_direction_deg'])
        dir2 = math.radians(after_sample['wind_direction_deg'])

        # Convert to vectors, interpolate, convert back
        x = math.cos(dir1) * (1 - weight) + math.cos(dir2) * weight
        y = math.sin(dir1) * (1 - weight) + math.sin(dir2) * weight
        wind_direction = (math.degrees(math.atan2(y, x)) + 360) % 360

        return {
            'wind_speed_kmh': wind_speed,
            'wind_direction_deg': wind_direction
        }

    def _haversine_distance(self, lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        """Calculate distance between two coordinates in km"""
        R = 6371  # Earth radius in km

        lat1_rad = math.radians(lat1)
        lat2_rad = math.radians(lat2)
        delta_lat = math.radians(lat2 - lat1)
        delta_lon = math.radians(lon2 - lon1)

        a = math.sin(delta_lat/2)**2 + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(delta_lon/2)**2
        c = 2 * math.asin(math.sqrt(a))

        return R * c


# Import timedelta for time calculations
from datetime import timedelta
