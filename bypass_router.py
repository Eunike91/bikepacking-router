"""
City Bypass Router
Generates alternative routes that bypass cities during rush hour
"""

import math
from typing import Dict, List, Optional, Tuple
from brouter_client import BRouterClient
from cities_database import CityDetector
from traffic_manager import TrafficManager
from physics_model import CyclingPhysicsModel


class BypassRouter:
    """Generates and compares city bypass routes"""

    def __init__(self):
        self.brouter = BRouterClient()
        self.city_detector = CityDetector()

    def calculate_bypass_point(self,
                               city_lat: float,
                               city_lon: float,
                               route_bearing: float,
                               distance_km: float = 20) -> Tuple[float, float]:
        """
        Calculate a point outside the city to route through

        Args:
            city_lat, city_lon: City center coordinates
            route_bearing: Direction of travel in degrees
            distance_km: How far from city to place bypass point (default 20km)

        Returns:
            (lat, lon) of bypass point
        """
        # Calculate point perpendicular to route bearing
        # This creates a bypass around the city
        perpendicular_bearing = (route_bearing + 90) % 360

        # Convert distance to degrees (approximately)
        R = 6371  # Earth radius in km
        distance_rad = distance_km / R

        lat_rad = math.radians(city_lat)
        lon_rad = math.radians(city_lon)
        bearing_rad = math.radians(perpendicular_bearing)

        # Calculate new position
        new_lat_rad = math.asin(
            math.sin(lat_rad) * math.cos(distance_rad) +
            math.cos(lat_rad) * math.sin(distance_rad) * math.cos(bearing_rad)
        )

        new_lon_rad = lon_rad + math.atan2(
            math.sin(bearing_rad) * math.sin(distance_rad) * math.cos(lat_rad),
            math.cos(distance_rad) - math.sin(lat_rad) * math.sin(new_lat_rad)
        )

        return math.degrees(new_lat_rad), math.degrees(new_lon_rad)

    def get_bypass_route(self,
                        start_lat: float,
                        start_lon: float,
                        end_lat: float,
                        end_lon: float,
                        city_to_avoid: Dict,
                        profile: str = 'fastbike') -> Optional[Dict]:
        """
        Get a route that bypasses a specific city

        Args:
            start_lat, start_lon: Route start
            end_lat, end_lon: Route destination
            city_to_avoid: City dict with lat, lon
            profile: BRouter profile

        Returns:
            Route data or None
        """
        # Calculate bearing of original route
        bearing = self._calculate_bearing(start_lat, start_lon, end_lat, end_lon)

        # Calculate bypass waypoint (20km outside city)
        bypass_lat, bypass_lon = self.calculate_bypass_point(
            city_to_avoid['lat'],
            city_to_avoid['lon'],
            bearing,
            distance_km=20
        )

        # Request route with bypass waypoint
        # BRouter accepts multiple points: start|waypoint|end
        return self.brouter.get_route_with_waypoints(
            [(start_lat, start_lon), (bypass_lat, bypass_lon), (end_lat, end_lon)],
            profile
        )

    def compare_routes_with_traffic(self,
                                   start_lat: float,
                                   start_lon: float,
                                   end_lat: float,
                                   end_lon: float,
                                   departure_time,
                                   physics_model: CyclingPhysicsModel,
                                   traffic_mgr: TrafficManager) -> Dict:
        """
        Compare direct route vs bypass routes for cities with traffic

        Returns:
            {
                'direct_route': {...},
                'bypass_routes': [{...}],
                'recommendation': str,
                'rush_hour_cities': [...],
                'traffic_data_available': bool
            }
        """
        try:
            # Get direct route
            direct_route = self.brouter.get_route(start_lat, start_lon, end_lat, end_lon, 'fastbike')

            if not direct_route:
                return {'error': 'Could not calculate direct route', 'traffic_data_available': False}
        except Exception as e:
            print(f"Error fetching route: {e}")
            return {'error': f'Route calculation failed: {str(e)}', 'traffic_data_available': False}

        # Analyze direct route
        direct_summary = self.brouter.get_route_summary(direct_route)
        direct_segments = self.brouter.parse_route_segments(direct_route, 1000)
        direct_coords = direct_summary['coordinates']

        # Calculate physics time
        direct_physics = physics_model.calculate_route_time(direct_segments, 'road')

        # Try to analyze traffic - if it fails, continue without traffic data
        traffic_data_available = True
        try:
            direct_traffic = traffic_mgr.analyze_route_traffic(
                direct_coords,
                direct_segments,
                departure_time
            )
            direct_total_time = direct_physics['total_time_minutes'] + direct_traffic['total_traffic_delay_minutes']
        except Exception as e:
            print(f"Traffic analysis failed: {e}")
            print("Continuing without traffic data")
            traffic_data_available = False
            direct_traffic = {
                'cities_encountered': [],
                'total_traffic_delay_minutes': 0,
                'rush_hour_cities': [],
                'recommendations': []
            }
            direct_total_time = direct_physics['total_time_minutes']

        result = {
            'direct_route': {
                'name': 'Direct Route',
                'distance_km': direct_summary['distance_km'],
                'time_without_traffic_minutes': direct_physics['total_time_minutes'],
                'traffic_delay_minutes': direct_traffic['total_traffic_delay_minutes'],
                'total_time_minutes': direct_total_time,
                'elevation_gain_m': direct_summary['elevation_gain_m'],
                'coordinates': direct_coords,
                'traffic_analysis': direct_traffic
            },
            'bypass_routes': [],
            'rush_hour_cities': direct_traffic['rush_hour_cities'],
            'traffic_data_available': traffic_data_available
        }

        # For each rush hour city, calculate bypass route (only if traffic data available)
        bypass_routes = []

        if traffic_data_available:
            for city in direct_traffic['rush_hour_cities']:
                try:
                    bypass_route_data = self.get_bypass_route(
                        start_lat, start_lon, end_lat, end_lon,
                        city, 'fastbike'
                    )

                    if bypass_route_data:
                        bypass_summary = self.brouter.get_route_summary(bypass_route_data)
                        bypass_segments = self.brouter.parse_route_segments(bypass_route_data, 1000)
                        bypass_coords = bypass_summary['coordinates']

                        # Calculate physics time for bypass
                        bypass_physics = physics_model.calculate_route_time(bypass_segments, 'road')

                        # Analyze traffic for bypass (should have less!)
                        bypass_traffic = traffic_mgr.analyze_route_traffic(
                            bypass_coords,
                            bypass_segments,
                            departure_time
                        )

                        bypass_total_time = bypass_physics['total_time_minutes'] + bypass_traffic['total_traffic_delay_minutes']

                        time_saved = direct_total_time - bypass_total_time
                        distance_difference = bypass_summary['distance_km'] - direct_summary['distance_km']

                        # Only include bypass if it's less than 5km longer OR saves more than 10 minutes
                        if distance_difference < 5 or time_saved > 10:
                            bypass_routes.append({
                                'name': f'Bypass {city["name"]}',
                                'city_avoided': city['name'],
                                'distance_km': bypass_summary['distance_km'],
                                'time_without_traffic_minutes': bypass_physics['total_time_minutes'],
                                'traffic_delay_minutes': bypass_traffic['total_traffic_delay_minutes'],
                                'total_time_minutes': bypass_total_time,
                                'elevation_gain_m': bypass_summary['elevation_gain_m'],
                                'coordinates': bypass_coords,
                                'time_saved_vs_direct_minutes': time_saved,
                                'distance_difference_km': distance_difference
                            })
                except Exception as e:
                    print(f"Error calculating bypass for {city['name']}: {e}")
                    # Continue with next city

        result['bypass_routes'] = bypass_routes

        # Generate recommendation
        if result['rush_hour_cities']:
            if bypass_routes:
                fastest_bypass = min(bypass_routes, key=lambda r: r['total_time_minutes'])

                if fastest_bypass['time_saved_vs_direct_minutes'] > 5:
                    result['recommendation'] = (
                        f"Bypass {fastest_bypass['city_avoided']} to save {fastest_bypass['time_saved_vs_direct_minutes']:.0f} minutes "
                        f"(adds {fastest_bypass['distance_difference_km']:.1f}km but avoids rush hour traffic)"
                    )
                    result['fastest_route'] = 'bypass'
                else:
                    result['recommendation'] = (
                        "Direct route is best. Bike paths through city likely avoid most traffic."
                    )
                    result['fastest_route'] = 'direct'
            else:
                # Rush hour cities detected but bypass didn't meet threshold
                city_names = ', '.join([c['name'] for c in result['rush_hour_cities']])
                result['recommendation'] = (
                    f"Rush hour traffic detected in {city_names}, but bypass routes don't meet threshold "
                    f"(>5km longer and <10min faster). Direct route via bike paths is likely best."
                )
                result['fastest_route'] = 'direct'
        else:
            result['recommendation'] = "No rush hour cities encountered. Direct route is optimal."
            result['fastest_route'] = 'direct'

        return result

    def _calculate_bearing(self, lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        """Calculate bearing between two points"""
        lat1_rad = math.radians(lat1)
        lat2_rad = math.radians(lat2)
        delta_lon = math.radians(lon2 - lon1)

        x = math.sin(delta_lon) * math.cos(lat2_rad)
        y = math.cos(lat1_rad) * math.sin(lat2_rad) - math.sin(lat1_rad) * math.cos(lat2_rad) * math.cos(delta_lon)

        bearing = math.atan2(x, y)
        return (math.degrees(bearing) + 360) % 360
