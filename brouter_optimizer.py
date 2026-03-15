"""
BRouter-based Route Optimizer
Fetches multiple route options and calculates realistic times using physics
"""

from typing import Dict, List
from brouter_client import BRouterClient
from physics_model import CyclingPhysicsModel


class BRouterOptimizer:
    """Optimizes routes using BRouter and physics-based time calculations"""

    def __init__(self):
        self.brouter = BRouterClient()

    def optimize_routes(self,
                       start_lat: float,
                       start_lon: float,
                       end_lat: float,
                       end_lon: float,
                       physics_model: CyclingPhysicsModel) -> Dict:
        """
        Get multiple routes and calculate realistic times

        Returns:
            {
                'routes': [
                    {
                        'name': str,
                        'profile': str,
                        'distance_km': float,
                        'brouter_time': str,  # BRouter's estimate
                        'physics_time': str,   # Our calculation
                        'physics_time_minutes': float,
                        'elevation_gain_m': float,
                        'avg_speed_kmh': float,
                        'surface_type': str,
                        'coordinates': list,
                        'is_fastest_brouter': bool,
                        'is_fastest_physics': bool
                    },
                    ...
                ],
                'fastest_by_brouter': str,  # Route name
                'fastest_by_physics': str,   # Route name
                'comparison': Dict
            }
        """
        # Fetch multiple route options
        routes_data = self.brouter.get_multiple_routes(
            start_lat, start_lon, end_lat, end_lon
        )

        analyzed_routes = []

        for route_name, route_data in routes_data.items():
            if not route_data:
                print(f"Warning: {route_name} route not available")
                continue

            # Get route summary from BRouter
            summary = self.brouter.get_route_summary(route_data)

            # Parse into segments for physics calculation
            segments = self.brouter.parse_route_segments(route_data, segment_length_m=1000)

            # Determine surface type
            surface_type = 'gravel' if route_name == 'trekking' else 'road'

            # Calculate realistic time using physics
            physics_result = physics_model.calculate_route_time(segments, surface_type=surface_type)

            analyzed_routes.append({
                'name': self._get_route_display_name(route_name),
                'profile': route_name,
                'distance_km': round(summary['distance_km'], 2),
                'brouter_time': self._format_time(summary['brouter_time_minutes']),
                'brouter_time_minutes': round(summary['brouter_time_minutes'], 1),
                'physics_time': physics_result['total_time_formatted'],
                'physics_time_minutes': round(physics_result['total_time_minutes'], 1),
                'elevation_gain_m': round(summary['elevation_gain_m'], 0),
                'avg_speed_kmh': round(physics_result['avg_speed_kmh'], 1),
                'surface_type': surface_type,
                'coordinates': summary['coordinates'],
                'num_segments': len(segments),
                'segments': segments  # Store segments for wind calculation
            })

        # Find fastest routes
        fastest_brouter = min(analyzed_routes, key=lambda r: r['brouter_time_minutes'])
        fastest_physics = min(analyzed_routes, key=lambda r: r['physics_time_minutes'])

        # Mark fastest routes
        for route in analyzed_routes:
            route['is_fastest_brouter'] = (route['name'] == fastest_brouter['name'])
            route['is_fastest_physics'] = (route['name'] == fastest_physics['name'])

        # Create comparison
        time_diff_minutes = abs(fastest_brouter['physics_time_minutes'] - fastest_physics['physics_time_minutes'])

        comparison = {
            'fastest_by_brouter': fastest_brouter['name'],
            'fastest_by_physics': fastest_physics['name'],
            'same_route': (fastest_brouter['name'] == fastest_physics['name']),
            'time_difference_minutes': round(time_diff_minutes, 1),
            'explanation': self._generate_comparison_text(fastest_brouter, fastest_physics)
        }

        return {
            'routes': analyzed_routes,
            'fastest_by_brouter': fastest_brouter['name'],
            'fastest_by_physics': fastest_physics['name'],
            'comparison': comparison
        }

    def _get_route_display_name(self, profile: str) -> str:
        """Convert profile name to display name"""
        names = {
            'fastest': 'Fastest (Road)',
            'shortest': 'Shortest Distance',
            'safest': 'Safest (Low Traffic)',
            'trekking': 'Trekking (Gravel Allowed)'
        }
        return names.get(profile, profile.title())

    def _format_time(self, minutes: float) -> str:
        """Format minutes as Xh Ym"""
        hours = int(minutes // 60)
        mins = int(minutes % 60)
        return f"{hours}h {mins}m"

    def _generate_comparison_text(self, brouter_fastest: Dict, physics_fastest: Dict) -> str:
        """Generate explanation of route comparison"""
        if brouter_fastest['name'] == physics_fastest['name']:
            return f"Both BRouter and physics calculations agree: {brouter_fastest['name']} is fastest."
        else:
            return (f"BRouter suggests {brouter_fastest['name']} "
                   f"({brouter_fastest['brouter_time']}), but based on your FTP/weight, "
                   f"{physics_fastest['name']} will be faster for you "
                   f"({physics_fastest['physics_time']}).")
