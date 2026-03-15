"""
Cities Database for Traffic Detection
Contains major European cities > 100k population
"""

import math
from typing import List, Dict, Tuple

# Major European cities > 100k population
MAJOR_CITIES = [
    # Austria
    {"name": "Vienna", "lat": 48.2082, "lon": 16.3738, "population": 1900000},
    {"name": "Graz", "lat": 47.0707, "lon": 15.4395, "population": 290000},
    {"name": "Linz", "lat": 48.3064, "lon": 14.2861, "population": 200000},
    {"name": "Salzburg", "lat": 47.8095, "lon": 13.0550, "population": 150000},
    {"name": "Innsbruck", "lat": 47.2692, "lon": 11.4041, "population": 130000},
    {"name": "St. Pölten", "lat": 48.2042, "lon": 15.6262, "population": 55000},  # Including medium cities in Austria

    # Germany (nearby)
    {"name": "Munich", "lat": 48.1351, "lon": 11.5820, "population": 1500000},
    {"name": "Berlin", "lat": 52.5200, "lon": 13.4050, "population": 3700000},
    {"name": "Hamburg", "lat": 53.5511, "lon": 9.9937, "population": 1800000},
    {"name": "Frankfurt", "lat": 50.1109, "lon": 8.6821, "population": 750000},
    {"name": "Stuttgart", "lat": 48.7758, "lon": 9.1829, "population": 630000},

    # Czech Republic
    {"name": "Prague", "lat": 50.0755, "lon": 14.4378, "population": 1300000},
    {"name": "Brno", "lat": 49.1951, "lon": 16.6068, "population": 380000},

    # Slovakia
    {"name": "Bratislava", "lat": 48.1486, "lon": 17.1077, "population": 430000},

    # Hungary
    {"name": "Budapest", "lat": 47.4979, "lon": 19.0402, "population": 1750000},

    # Italy (northern)
    {"name": "Milan", "lat": 45.4642, "lon": 9.1900, "population": 1400000},
    {"name": "Venice", "lat": 45.4408, "lon": 12.3155, "population": 260000},

    # Switzerland
    {"name": "Zurich", "lat": 47.3769, "lon": 8.5417, "population": 420000},
    {"name": "Geneva", "lat": 46.2044, "lon": 6.1432, "population": 200000},
]


class CityDetector:
    """Detects cities along a route path"""

    def __init__(self, cities: List[Dict] = None):
        self.cities = cities if cities else MAJOR_CITIES

    def haversine_distance(self, lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        """Calculate distance between two points in km"""
        R = 6371  # Earth radius in km

        lat1_rad = math.radians(lat1)
        lat2_rad = math.radians(lat2)
        delta_lat = math.radians(lat2 - lat1)
        delta_lon = math.radians(lon2 - lon1)

        a = math.sin(delta_lat/2)**2 + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(delta_lon/2)**2
        c = 2 * math.asin(math.sqrt(a))

        return R * c

    def find_cities_along_route(self, route_coordinates: List[List[float]], threshold_km: float = 15) -> List[Dict]:
        """
        Find cities that the route passes near

        Args:
            route_coordinates: List of [lon, lat, ele] from route
            threshold_km: How close to city center to consider "passing through" (default 15km)

        Returns:
            List of cities with their closest point on route
        """
        cities_found = []

        for city in self.cities:
            min_distance = float('inf')
            closest_point_idx = -1

            # Check distance to each point on route
            for idx, coord in enumerate(route_coordinates):
                lon, lat = coord[0], coord[1]
                distance = self.haversine_distance(city['lat'], city['lon'], lat, lon)

                if distance < min_distance:
                    min_distance = distance
                    closest_point_idx = idx

            # If route passes within threshold, add city
            if min_distance <= threshold_km:
                cities_found.append({
                    'name': city['name'],
                    'lat': city['lat'],
                    'lon': city['lon'],
                    'population': city['population'],
                    'distance_from_route_km': round(min_distance, 2),
                    'route_point_index': closest_point_idx,
                    'route_coords': route_coordinates[closest_point_idx]
                })

        # Sort by order they appear on route
        cities_found.sort(key=lambda x: x['route_point_index'])

        return cities_found

    def get_city_size_category(self, population: int) -> str:
        """Categorize city by size"""
        if population >= 1000000:
            return "major_city"  # > 1M
        elif population >= 500000:
            return "large_city"  # 500k - 1M
        elif population >= 200000:
            return "medium_city"  # 200k - 500k
        else:
            return "small_city"  # 100k - 200k
