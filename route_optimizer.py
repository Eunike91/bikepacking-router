"""
Route Optimizer - Calculates and compares multiple route options
"""

import requests
import math
from typing import Dict, List, Optional, Tuple
from physics_model import CyclingPhysicsModel


class RouteOptimizer:
    """Handles route calculation with multiple APIs and physics-based optimization"""

    def __init__(self, graphhopper_api_key: str, openweather_api_key: str):
        self.graphhopper_key = graphhopper_api_key
        self.openweather_key = openweather_api_key

    def get_wind_data(self, lat: float, lon: float) -> Optional[Dict]:
        """Fetch wind data from OpenWeatherMap"""
        if not self.openweather_key:
            return None

        try:
            url = f"https://api.openweathermap.org/data/2.5/weather"
            params = {
                'lat': lat,
                'lon': lon,
                'appid': self.openweather_key,
                'units': 'metric'
            }
            response = requests.get(url, params=params, timeout=5)

            if response.status_code == 200:
                data = response.json()
                return {
                    'speed_kmh': data['wind']['speed'] * 3.6,  # m/s to km/h
                    'direction_deg': data['wind'].get('deg', 0)
                }
        except Exception as e:
            print(f"Error fetching wind data: {e}")

        return None

    def calculate_bearing(self, lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        """Calculate bearing between two points in degrees"""
        lat1_rad = math.radians(lat1)
        lat2_rad = math.radians(lat2)
        delta_lon = math.radians(lon2 - lon1)

        x = math.sin(delta_lon) * math.cos(lat2_rad)
        y = math.cos(lat1_rad) * math.sin(lat2_rad) - math.sin(lat1_rad) * math.cos(lat2_rad) * math.cos(delta_lon)

        bearing = math.atan2(x, y)
        bearing = math.degrees(bearing)
        return (bearing + 360) % 360

    def get_graphhopper_route(self,
                             start_lat: float,
                             start_lon: float,
                             end_lat: float,
                             end_lon: float,
                             profile: str = 'bike',
                             avoid_types: List[str] = None) -> Optional[Dict]:
        """
        Get route from GraphHopper API

        Profiles:
        - bike (road cycling)
        - bike2 (mountain biking)
        - racingbike (road racing)

        Avoid types: ['ferry', 'motorway', 'track', 'path']
        """
        if not self.graphhopper_key:
            return None

        try:
            url = "https://graphhopper.com/api/1/route"

            params = {
                'point': [f"{start_lat},{start_lon}", f"{end_lat},{end_lon}"],
                'profile': profile,
                'locale': 'en',
                'instructions': 'true',
                'calc_points': 'true',
                'points_encoded': 'false',
                'elevation': 'true',
                'key': self.graphhopper_key
            }

            if avoid_types:
                params['avoid'] = ','.join(avoid_types)

            response = requests.get(url, params=params, timeout=30)

            if response.status_code == 200:
                return response.json()
            else:
                print(f"GraphHopper error: {response.status_code}, {response.text}")
        except Exception as e:
            print(f"Error fetching GraphHopper route: {e}")

        return None

    def analyze_route_with_physics(self,
                                   route_data: Dict,
                                   physics_model: CyclingPhysicsModel,
                                   wind_data: Optional[Dict],
                                   route_type: str) -> Dict:
        """
        Analyze route using physics model for realistic time estimates

        Args:
            route_data: GraphHopper route response
            physics_model: CyclingPhysicsModel instance
            wind_data: Wind information dict
            route_type: 'road', 'mixed', 'gravel'
        """
        if not route_data or 'paths' not in route_data:
            return {}

        path = route_data['paths'][0]
        points = path['points']['coordinates']  # [lon, lat, ele]
        distance_m = path['distance']

        # Get surface type from route type
        surface_map = {
            'road': 'road',
            'mixed': 'gravel',
            'gravel': 'gravel',
            'mtb': 'track'
        }
        surface_type = surface_map.get(route_type, 'road')

        # Calculate total elevation gain
        elevation_gain = 0
        for i in range(1, len(points)):
            ele_diff = points[i][2] - points[i-1][2]
            if ele_diff > 0:
                elevation_gain += ele_diff

        # Estimate average gradient (simplified)
        avg_gradient = (elevation_gain / distance_m) * 100 if distance_m > 0 else 0

        # Calculate overall bearing
        start_point = points[0]
        end_point = points[-1]
        bearing = self.calculate_bearing(start_point[1], start_point[0], end_point[1], end_point[0])

        # Get wind information
        wind_speed = wind_data['speed_kmh'] if wind_data else 0
        wind_direction = wind_data['direction_deg'] if wind_data else 0

        # Calculate speed with physics model
        avg_speed = physics_model.calculate_speed(
            gradient_pct=avg_gradient,
            surface_type=surface_type,
            wind_speed_kmh=wind_speed,
            wind_direction_deg=wind_direction,
            heading_deg=bearing
        )

        # Apply surface speed factor
        speed_factor = physics_model.get_surface_speed_factor(surface_type)
        avg_speed *= speed_factor

        # Calculate time
        time_hours = (distance_m / 1000) / avg_speed if avg_speed > 0 else 0

        # Analyze surface composition from instructions
        surface_breakdown = self._analyze_surface_types(path.get('instructions', []))

        return {
            'distance_km': round(distance_m / 1000, 2),
            'time_hours': round(time_hours, 2),
            'time_minutes': round(time_hours * 60, 1),
            'elevation_gain_m': round(elevation_gain, 0),
            'avg_speed_kmh': round(avg_speed, 1),
            'avg_gradient_pct': round(avg_gradient, 2),
            'route_type': route_type,
            'surface_breakdown': surface_breakdown,
            'wind_impact': self._describe_wind_impact(bearing, wind_speed, wind_direction),
            'points': points
        }

    def _analyze_surface_types(self, instructions: List[Dict]) -> Dict:
        """Analyze road surface types from route instructions"""
        surface_distances = {
            'paved': 0,
            'gravel': 0,
            'unpaved': 0,
            'path': 0
        }

        for instruction in instructions:
            distance = instruction.get('distance', 0)
            street_name = instruction.get('street_name', '').lower()

            # Simple heuristic based on street type
            if 'path' in street_name or 'trail' in street_name:
                surface_distances['path'] += distance
            elif 'track' in street_name or 'forestry' in street_name:
                surface_distances['unpaved'] += distance
            elif 'gravel' in street_name:
                surface_distances['gravel'] += distance
            else:
                surface_distances['paved'] += distance

        total = sum(surface_distances.values())
        if total == 0:
            return {'paved': 100}

        return {
            surface: round((dist / total) * 100, 1)
            for surface, dist in surface_distances.items()
            if dist > 0
        }

    def _describe_wind_impact(self, bearing: float, wind_speed: float, wind_direction: float) -> str:
        """Generate human-readable wind impact description"""
        if wind_speed < 10:
            return "Light wind, minimal impact"

        wind_angle = abs(((wind_direction - bearing) + 180) % 360 - 180)

        if wind_angle <= 45:
            return f"Strong headwind ({wind_speed:.0f} km/h), significant slowdown expected"
        elif wind_angle <= 135:
            return f"Crosswind ({wind_speed:.0f} km/h), moderate impact"
        else:
            return f"Tailwind ({wind_speed:.0f} km/h), speed boost expected"

    def compare_routes(self,
                      start_lat: float,
                      start_lon: float,
                      end_lat: float,
                      end_lon: float,
                      physics_model: CyclingPhysicsModel,
                      thresholds: Dict) -> Dict:
        """
        Compare road and alternative routes

        Args:
            thresholds: {
                'distance_saved_km': float,  # Min km saved to show alternative
                'time_saved_min': float      # Min minutes saved to show alternative
            }
        """
        # Get wind data for start location
        wind_data = self.get_wind_data(start_lat, start_lon)

        # Get road-optimized route
        road_route = self.get_graphhopper_route(
            start_lat, start_lon, end_lat, end_lon,
            profile='bike',
            avoid_types=['track', 'path']
        )

        if not road_route:
            return {'error': 'Could not calculate road route'}

        road_analysis = self.analyze_route_with_physics(
            road_route, physics_model, wind_data, 'road'
        )

        result = {
            'recommended_route': road_analysis,
            'alternatives': []
        }

        # Get alternative route (allows gravel/unpaved)
        alt_route = self.get_graphhopper_route(
            start_lat, start_lon, end_lat, end_lon,
            profile='bike',
            avoid_types=[]  # Allow all surface types
        )

        if alt_route:
            alt_analysis = self.analyze_route_with_physics(
                alt_route, physics_model, wind_data, 'mixed'
            )

            # Check if alternative meets threshold
            distance_saved = road_analysis['distance_km'] - alt_analysis['distance_km']
            time_saved = road_analysis['time_minutes'] - alt_analysis['time_minutes']

            if (distance_saved >= thresholds['distance_saved_km'] or
                time_saved >= thresholds['time_saved_min']):

                alt_analysis['savings'] = {
                    'distance_km': round(distance_saved, 1),
                    'time_minutes': round(time_saved, 1)
                }

                result['alternatives'].append(alt_analysis)

        return result
