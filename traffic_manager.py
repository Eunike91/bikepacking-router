"""
Traffic Manager
Handles city traffic detection and routing with TomTom historical patterns
"""

import requests
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from cities_database import CityDetector


class TrafficManager:
    """Manages traffic-aware routing decisions"""

    def __init__(self, tomtom_api_key: str):
        self.tomtom_key = tomtom_api_key
        self.city_detector = CityDetector()

        # Rush hour definitions (local time)
        self.rush_hours = {
            'morning': {'start': 7, 'end': 9},  # 7am - 9am
            'evening': {'start': 17, 'end': 19}  # 5pm - 7pm
        }

    def calculate_segment_etas(self, segments: List[Dict], departure_time: datetime) -> List[Dict]:
        """
        Calculate estimated arrival time for each segment

        Args:
            segments: List of route segments with time_seconds
            departure_time: When you start riding

        Returns:
            Segments with 'eta' field added
        """
        current_time = departure_time
        segments_with_eta = []

        for seg in segments:
            # Add travel time to current time
            travel_seconds = seg.get('time_seconds', 0)
            arrival_time = current_time + timedelta(seconds=travel_seconds)

            seg_copy = seg.copy()
            seg_copy['eta'] = arrival_time
            seg_copy['eta_hour'] = arrival_time.hour
            seg_copy['eta_day_of_week'] = arrival_time.weekday()  # 0=Monday, 6=Sunday

            segments_with_eta.append(seg_copy)

            # Update current time for next segment
            current_time = arrival_time

        return segments_with_eta

    def is_rush_hour(self, time: datetime) -> Dict:
        """
        Check if given time is during rush hour

        Returns:
            {
                'is_rush_hour': bool,
                'period': 'morning'|'evening'|None,
                'severity': 'high'|'medium'|'low'
            }
        """
        hour = time.hour
        day_of_week = time.weekday()  # 0=Monday, 6=Sunday

        # Weekend traffic is lighter
        is_weekend = day_of_week >= 5

        # Check morning rush hour
        if self.rush_hours['morning']['start'] <= hour < self.rush_hours['morning']['end']:
            return {
                'is_rush_hour': not is_weekend,
                'period': 'morning',
                'severity': 'medium' if is_weekend else 'high'
            }

        # Check evening rush hour
        if self.rush_hours['evening']['start'] <= hour < self.rush_hours['evening']['end']:
            return {
                'is_rush_hour': not is_weekend,
                'period': 'evening',
                'severity': 'medium' if is_weekend else 'high'
            }

        return {
            'is_rush_hour': False,
            'period': None,
            'severity': 'low'
        }

    def get_tomtom_traffic_delay(self, lat: float, lon: float, arrival_time: datetime) -> Optional[int]:
        """
        Get historical traffic delay from TomTom (not implemented yet - requires paid tier)
        For now, uses simple heuristics

        Returns:
            Delay in seconds, or None if no data
        """
        # TomTom Historical Speed API would go here
        # For now, return None to use heuristics
        return None

    def estimate_city_delay(self, city: Dict, arrival_time: datetime) -> int:
        """
        Estimate traffic delay through a city

        Args:
            city: City dict with name, population, etc
            arrival_time: When you'll arrive at city

        Returns:
            Estimated delay in seconds
        """
        rush_hour_info = self.is_rush_hour(arrival_time)

        # Base delay by city size (seconds)
        size_delays = {
            'major_city': 300,   # 5 min base (Vienna, Prague, etc)
            'large_city': 180,   # 3 min base
            'medium_city': 120,  # 2 min base
            'small_city': 60     # 1 min base
        }

        city_size = self.city_detector.get_city_size_category(city['population'])
        base_delay = size_delays.get(city_size, 120)

        # Multiply by rush hour factor
        if rush_hour_info['is_rush_hour']:
            if rush_hour_info['severity'] == 'high':
                delay = base_delay * 3  # 3x delay during peak rush hour
            else:
                delay = base_delay * 2  # 2x delay on weekends
        else:
            delay = base_delay  # Normal traffic

        return int(delay)

    def analyze_route_traffic(self,
                             route_coordinates: List[List[float]],
                             segments: List[Dict],
                             departure_time: datetime) -> Dict:
        """
        Analyze traffic for entire route

        Returns:
            {
                'cities_encountered': [...],
                'total_traffic_delay_minutes': float,
                'rush_hour_cities': [...],
                'recommendations': [...]
            }
        """
        # Find cities along route
        cities = self.city_detector.find_cities_along_route(route_coordinates, threshold_km=15)

        # Calculate ETAs for all segments
        segments_with_eta = self.calculate_segment_etas(segments, departure_time)

        # Analyze each city
        cities_with_traffic = []
        total_delay_seconds = 0

        for city in cities:
            # Find segment where we pass through city
            route_point_idx = city['route_point_index']

            # Find corresponding segment (approximate)
            seg_idx = min(route_point_idx, len(segments_with_eta) - 1)
            if seg_idx < len(segments_with_eta):
                segment = segments_with_eta[seg_idx]
                arrival_time = segment['eta']

                # Calculate delay
                delay_seconds = self.estimate_city_delay(city, arrival_time)
                rush_hour_info = self.is_rush_hour(arrival_time)

                city_traffic_info = {
                    **city,
                    'arrival_time': arrival_time.strftime('%H:%M'),
                    'arrival_day': arrival_time.strftime('%A'),
                    'rush_hour_info': rush_hour_info,
                    'estimated_delay_minutes': round(delay_seconds / 60, 1),
                    'estimated_delay_seconds': delay_seconds
                }

                cities_with_traffic.append(city_traffic_info)
                total_delay_seconds += delay_seconds

        # Generate recommendations
        rush_hour_cities = [c for c in cities_with_traffic if c['rush_hour_info']['is_rush_hour']]

        recommendations = []
        if rush_hour_cities:
            for city in rush_hour_cities:
                recommendations.append(
                    f"Consider avoiding {city['name']} city center - "
                    f"arriving at {city['arrival_time']} during {city['rush_hour_info']['period']} rush hour "
                    f"(estimated delay: {city['estimated_delay_minutes']} min)"
                )

        return {
            'cities_encountered': cities_with_traffic,
            'total_traffic_delay_minutes': round(total_delay_seconds / 60, 1),
            'total_traffic_delay_seconds': total_delay_seconds,
            'rush_hour_cities': rush_hour_cities,
            'recommendations': recommendations,
            'departure_time': departure_time.strftime('%Y-%m-%d %H:%M'),
            'num_cities': len(cities_with_traffic)
        }
