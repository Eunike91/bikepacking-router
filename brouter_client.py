"""
BRouter API Client
Fetches cycling routes with elevation profiles from BRouter
"""

import requests
from typing import Dict, List, Optional, Tuple


class BRouterClient:
    """Client for BRouter routing API"""

    def __init__(self, base_url: str = "https://brouter.de/brouter"):
        self.base_url = base_url

    def get_route(self,
                 start_lat: float,
                 start_lon: float,
                 end_lat: float,
                 end_lon: float,
                 profile: str = 'fastbike') -> Optional[Dict]:
        """
        Get route from BRouter

        Profiles:
        - fastbike: Fast road cycling
        - fastbike-lowtraffic: Safer roads, less traffic
        - trekking: Allows gravel and unpaved
        - shortest: Absolute shortest distance
        - safety: Prioritize bike paths

        Returns:
            {
                'type': 'FeatureCollection',
                'features': [{
                    'geometry': {
                        'coordinates': [[lon, lat, ele], ...],
                        'type': 'LineString'
                    },
                    'properties': {
                        'track-length': meters,
                        'filtered ascend': meters,
                        'plain-ascend': meters,
                        'total-time': seconds,
                        'total-energy': joules,
                        'cost': (BRouter internal cost)
                    }
                }]
            }
        """
        try:
            url = self.base_url
            params = {
                'lonlats': f"{start_lon},{start_lat}|{end_lon},{end_lat}",
                'profile': profile,
                'alternativeidx': '0',
                'format': 'geojson'
            }

            response = requests.get(url, params=params, timeout=30)

            if response.status_code == 200:
                data = response.json()
                return data
            else:
                print(f"BRouter error: {response.status_code}")
                return None

        except Exception as e:
            print(f"Error fetching BRouter route: {e}")
            return None

    def get_route_with_waypoints(self,
                                waypoints: List[Tuple[float, float]],
                                profile: str = 'fastbike') -> Optional[Dict]:
        """
        Get route through multiple waypoints (for bypass routing)

        Args:
            waypoints: List of (lat, lon) tuples: [(start_lat, start_lon), (waypoint_lat, waypoint_lon), (end_lat, end_lon)]
            profile: BRouter profile to use

        Returns:
            BRouter GeoJSON response or None
        """
        try:
            # BRouter format: lon1,lat1|lon2,lat2|lon3,lat3
            lonlats = "|".join([f"{lon},{lat}" for lat, lon in waypoints])

            url = self.base_url
            params = {
                'lonlats': lonlats,
                'profile': profile,
                'alternativeidx': '0',
                'format': 'geojson'
            }

            response = requests.get(url, params=params, timeout=30)

            if response.status_code == 200:
                data = response.json()
                return data
            else:
                print(f"BRouter waypoint route error: {response.status_code}")
                return None

        except Exception as e:
            print(f"Error fetching BRouter waypoint route: {e}")
            return None

    def get_multiple_routes(self,
                           start_lat: float,
                           start_lon: float,
                           end_lat: float,
                           end_lon: float) -> Dict[str, Optional[Dict]]:
        """
        Get multiple route options with different profiles

        Returns:
            {
                'fastest': route_data,
                'shortest': route_data,
                'flattest': route_data,
                'trekking': route_data (gravel allowed)
            }
        """
        profiles_to_fetch = {
            'fastest': 'fastbike',
            'shortest': 'shortest',
            'safest': 'fastbike-lowtraffic',
            'trekking': 'trekking'
        }

        routes = {}
        for route_type, profile in profiles_to_fetch.items():
            route = self.get_route(start_lat, start_lon, end_lat, end_lon, profile)
            routes[route_type] = route

        return routes

    def parse_route_segments(self, route_data: Dict, segment_length_m: float = 1000) -> List[Dict]:
        """
        Parse route into segments for physics calculations

        Args:
            route_data: BRouter GeoJSON response
            segment_length_m: Target segment length in meters (default 1km)

        Returns:
            List of segments:
            [{
                'start_coord': [lon, lat, ele],
                'end_coord': [lon, lat, ele],
                'distance_m': float,
                'elevation_change_m': float,
                'gradient_pct': float
            }, ...]
        """
        if not route_data or 'features' not in route_data:
            return []

        feature = route_data['features'][0]
        coordinates = feature['geometry']['coordinates']  # [[lon, lat, ele], ...]

        segments = []
        accumulated_dist = 0
        segment_start_idx = 0

        for i in range(1, len(coordinates)):
            # Calculate distance between consecutive points
            dist = self._haversine_distance(
                coordinates[i-1][1], coordinates[i-1][0],
                coordinates[i][1], coordinates[i][0]
            )
            accumulated_dist += dist

            # Create segment when reaching target length or at end
            if accumulated_dist >= segment_length_m or i == len(coordinates) - 1:
                start_coord = coordinates[segment_start_idx]
                end_coord = coordinates[i]

                elevation_change = end_coord[2] - start_coord[2]
                gradient = (elevation_change / accumulated_dist * 100) if accumulated_dist > 0 else 0

                segments.append({
                    'start_coord': start_coord,
                    'end_coord': end_coord,
                    'distance_m': accumulated_dist,
                    'elevation_change_m': elevation_change,
                    'gradient_pct': gradient
                })

                # Reset for next segment
                segment_start_idx = i
                accumulated_dist = 0

        return segments

    def _haversine_distance(self, lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        """Calculate distance between two coordinates in meters"""
        import math

        R = 6371000  # Earth radius in meters

        lat1_rad = math.radians(lat1)
        lat2_rad = math.radians(lat2)
        delta_lat = math.radians(lat2 - lat1)
        delta_lon = math.radians(lon2 - lon1)

        a = math.sin(delta_lat/2)**2 + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(delta_lon/2)**2
        c = 2 * math.asin(math.sqrt(a))

        return R * c

    def get_route_summary(self, route_data: Dict) -> Dict:
        """
        Extract summary information from BRouter route

        Returns:
            {
                'distance_km': float,
                'brouter_time_hours': float,  # BRouter's estimate
                'elevation_gain_m': float,
                'coordinates': [[lon, lat, ele], ...]
            }
        """
        if not route_data or 'features' not in route_data:
            return {}

        feature = route_data['features'][0]
        properties = feature['properties']
        coordinates = feature['geometry']['coordinates']

        # BRouter returns some values as strings, convert to float
        track_length = float(properties.get('track-length', 0))
        total_time = float(properties.get('total-time', 0))
        filtered_ascend = float(properties.get('filtered ascend', 0))
        plain_ascend = float(properties.get('plain-ascend', 0))

        return {
            'distance_km': track_length / 1000,
            'brouter_time_hours': total_time / 3600,
            'brouter_time_minutes': total_time / 60,
            'elevation_gain_m': filtered_ascend,
            'elevation_loss_m': plain_ascend - filtered_ascend,
            'coordinates': coordinates,
            'num_points': len(coordinates)
        }
