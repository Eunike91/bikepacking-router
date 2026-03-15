"""
Cycling Physics Model
Calculates realistic cycling speeds based on rider power, weight, wind, gradient, and surface
"""

import math
from typing import Dict, List


class CyclingPhysicsModel:
    """
    Physics-based cycling speed calculator
    Based on power balance equation: Power = Air Resistance + Rolling Resistance + Gravity
    """

    # Physical constants
    AIR_DENSITY = 1.225  # kg/m³ at sea level, 15°C
    GRAVITY = 9.81  # m/s²

    # Surface coefficients (rolling resistance)
    SURFACE_CRR = {
        'road': 0.004,           # Smooth asphalt/paved
        'gravel': 0.015,         # Gravel road
        'track': 0.020,          # Unpaved track
        'path': 0.008,           # Bike path
        'cycleway': 0.004,       # Dedicated cycleway
    }

    # Drag coefficient * frontal area (CdA) by position
    CDA_BY_POSITION = {
        'drops': 0.300,       # Racing position (drops)
        'hoods': 0.350,       # Standard road position (hoods)
        'tops': 0.400,        # Relaxed position (tops)
        'upright': 0.500,     # Touring/commuting position
    }

    def __init__(self, rider_config: Dict):
        """
        Initialize physics model with rider configuration

        Args:
            rider_config: {
                'rider_weight_kg': float,      # Rider weight in kg
                'bike_weight_kg': float,        # Bike + gear weight in kg
                'ftp_watts': float,             # Functional Threshold Power
                'sustained_power_pct': float,   # % of FTP for sustained effort (default 0.75)
                'position': str,                # Riding position: drops, hoods, tops, upright
            }
        """
        self.rider_weight = rider_config['rider_weight_kg']
        self.bike_weight = rider_config['bike_weight_kg']
        self.total_weight = self.rider_weight + self.bike_weight
        self.ftp = rider_config['ftp_watts']
        self.sustained_power_pct = rider_config.get('sustained_power_pct', 0.75)
        self.sustained_power = self.ftp * self.sustained_power_pct
        self.position = rider_config.get('position', 'hoods')
        self.cda = self.CDA_BY_POSITION.get(self.position, 0.350)

    def calculate_speed(self,
                       gradient_pct: float,
                       surface_type: str,
                       wind_speed_kmh: float,
                       wind_direction_deg: float,
                       heading_deg: float) -> float:
        """
        Calculate sustainable cycling speed given conditions

        Args:
            gradient_pct: Road gradient in percent (positive = uphill)
            surface_type: Surface type from SURFACE_CRR keys
            wind_speed_kmh: Wind speed in km/h
            wind_direction_deg: Wind direction in degrees (0-360)
            heading_deg: Rider heading in degrees (0-360)

        Returns:
            Speed in km/h
        """
        # Calculate headwind component
        wind_speed_ms = wind_speed_kmh / 3.6  # Convert to m/s
        wind_angle = abs(((wind_direction_deg - heading_deg) + 180) % 360 - 180)
        headwind_component = wind_speed_ms * math.cos(math.radians(wind_angle))

        # Get rolling resistance coefficient
        crr = self.SURFACE_CRR.get(surface_type, 0.008)

        # Calculate gradient angle
        gradient_rad = math.atan(gradient_pct / 100)

        # Solve for speed using iterative approach
        # Power = (CdA * rho * (v + v_wind)^2 * v) / 2 + Crr * m * g * cos(theta) * v + m * g * sin(theta) * v

        # Binary search for speed
        speed_min = 0.1  # m/s
        speed_max = 20.0  # m/s (72 km/h max)
        tolerance = 0.5  # watts

        for _ in range(50):  # Max iterations
            speed_ms = (speed_min + speed_max) / 2

            # Air resistance power
            apparent_wind = speed_ms + headwind_component
            power_air = 0.5 * self.cda * self.AIR_DENSITY * (apparent_wind ** 2) * speed_ms

            # Rolling resistance power
            power_rolling = crr * self.total_weight * self.GRAVITY * math.cos(gradient_rad) * speed_ms

            # Gravity power (climbing/descending)
            power_gravity = self.total_weight * self.GRAVITY * math.sin(gradient_rad) * speed_ms

            # Total power required
            power_required = power_air + power_rolling + power_gravity

            # Check if we're close enough
            if abs(power_required - self.sustained_power) < tolerance:
                break

            # Adjust search range
            if power_required > self.sustained_power:
                speed_max = speed_ms
            else:
                speed_min = speed_ms

        # Convert to km/h
        return max(0, speed_ms * 3.6)

    def get_surface_speed_factor(self, surface_type: str) -> float:
        """
        Get speed reduction factor for surface handling/technical difficulty
        """
        factors = {
            'road': 1.00,
            'gravel': 0.85,      # 15% slower due to handling
            'track': 0.70,       # 30% slower
            'path': 0.95,
            'cycleway': 1.00,
        }
        return factors.get(surface_type, 0.90)

    def calculate_segment_time(self,
                              distance_m: float,
                              gradient_pct: float,
                              surface_type: str = 'road',
                              wind_speed_kmh: float = 0,
                              wind_direction_deg: float = 0,
                              heading_deg: float = 0) -> Dict:
        """
        Calculate time for a single route segment

        Args:
            distance_m: Segment distance in meters
            gradient_pct: Gradient percentage (positive = uphill)
            surface_type: Surface type
            wind_speed_kmh: Wind speed in km/h (optional)
            wind_direction_deg: Wind direction in degrees (optional)
            heading_deg: Segment heading in degrees (optional)

        Returns:
            {
                'time_seconds': float,
                'time_hours': float,
                'speed_kmh': float,
                'distance_km': float,
                'gradient_pct': float,
                'wind_impact_kmh': float,  # Speed change due to wind
                'time_without_wind_seconds': float  # Time this segment would take without wind
            }
        """
        # Calculate speed without wind
        speed_no_wind = self.calculate_speed(
            gradient_pct=gradient_pct,
            surface_type=surface_type,
            wind_speed_kmh=0,
            wind_direction_deg=0,
            heading_deg=0
        )

        # Calculate speed with wind
        speed_kmh = self.calculate_speed(
            gradient_pct=gradient_pct,
            surface_type=surface_type,
            wind_speed_kmh=wind_speed_kmh,
            wind_direction_deg=wind_direction_deg,
            heading_deg=heading_deg
        )

        # Apply surface factor
        speed_factor = self.get_surface_speed_factor(surface_type)
        speed_kmh *= speed_factor
        speed_no_wind *= speed_factor

        # Calculate time
        distance_km = distance_m / 1000
        time_hours = distance_km / speed_kmh if speed_kmh > 0 else 0
        time_seconds = time_hours * 3600

        # Calculate time without wind
        time_hours_no_wind = distance_km / speed_no_wind if speed_no_wind > 0 else 0
        time_seconds_no_wind = time_hours_no_wind * 3600

        return {
            'time_seconds': time_seconds,
            'time_hours': time_hours,
            'speed_kmh': speed_kmh,
            'distance_km': distance_km,
            'gradient_pct': gradient_pct,
            'wind_impact_kmh': speed_kmh - speed_no_wind,  # Negative = headwind slowing down
            'time_without_wind_seconds': time_seconds_no_wind
        }

    def calculate_route_time(self, segments: List[Dict], surface_type: str = 'road') -> Dict:
        """
        Calculate total route time from segments

        Args:
            segments: List of segments from BRouter with gradient info
            surface_type: Default surface type

        Returns:
            {
                'total_time_seconds': float,
                'total_time_hours': float,
                'total_time_formatted': str,
                'total_distance_km': float,
                'avg_speed_kmh': float,
                'segments_detail': list
            }
        """
        total_time = 0
        total_distance = 0
        segment_details = []

        for seg in segments:
            result = self.calculate_segment_time(
                distance_m=seg['distance_m'],
                gradient_pct=seg['gradient_pct'],
                surface_type=surface_type
            )

            total_time += result['time_seconds']
            total_distance += result['distance_km']
            segment_details.append(result)

        hours = int(total_time // 3600)
        minutes = int((total_time % 3600) // 60)
        time_formatted = f"{hours}h {minutes}m"

        return {
            'total_time_seconds': total_time,
            'total_time_hours': total_time / 3600,
            'total_time_minutes': total_time / 60,
            'total_time_formatted': time_formatted,
            'total_distance_km': total_distance,
            'avg_speed_kmh': (total_distance / (total_time / 3600)) if total_time > 0 else 0,
            'segments_detail': segment_details
        }

    def calculate_route_time_with_wind(self,
                                      segments: List[Dict],
                                      wind_samples: List[Dict],
                                      surface_type: str = 'road') -> Dict:
        """
        Calculate route time with wind data interpolated along route

        Args:
            segments: List of segments with start_coord, end_coord, distance_m, gradient_pct
            wind_samples: List of wind samples from WindManager with distance_km, wind_speed_kmh, wind_direction_deg
            surface_type: Default surface type

        Returns:
            {
                'total_time_seconds': float,
                'total_time_hours': float,
                'total_time_minutes': float,
                'total_time_formatted': str,
                'total_distance_km': float,
                'avg_speed_kmh': float,
                'wind_impact_minutes': float,  # Total time added/saved by wind
                'wind_summary': str,  # Human-readable wind impact
                'segments_detail': list
            }
        """
        total_time = 0
        total_distance = 0
        total_wind_impact_seconds = 0
        segment_details = []
        accumulated_distance_km = 0

        for seg in segments:
            # Calculate segment heading from start to end coordinates
            start_coord = seg['start_coord']
            end_coord = seg['end_coord']
            heading_deg = self._calculate_bearing(
                start_coord[1], start_coord[0],  # lat, lon
                end_coord[1], end_coord[0]
            )

            # Interpolate wind data for this segment's distance
            wind_data = self._interpolate_wind(accumulated_distance_km, wind_samples)

            # Calculate segment time with wind
            result = self.calculate_segment_time(
                distance_m=seg['distance_m'],
                gradient_pct=seg['gradient_pct'],
                surface_type=surface_type,
                wind_speed_kmh=wind_data['wind_speed_kmh'],
                wind_direction_deg=wind_data['wind_direction_deg'],
                heading_deg=heading_deg
            )

            total_time += result['time_seconds']
            total_distance += result['distance_km']
            accumulated_distance_km += result['distance_km']

            # Track wind impact (difference between time with wind and time without wind)
            wind_impact_seconds = result['time_seconds'] - result['time_without_wind_seconds']
            total_wind_impact_seconds += wind_impact_seconds

            segment_details.append({
                **result,
                'heading_deg': heading_deg,
                'wind_speed_kmh': wind_data['wind_speed_kmh'],
                'wind_direction_deg': wind_data['wind_direction_deg']
            })

        hours = int(total_time // 3600)
        minutes = int((total_time % 3600) // 60)
        time_formatted = f"{hours}h {minutes}m"

        wind_impact_minutes = total_wind_impact_seconds / 60

        # Generate wind summary
        # Positive impact = headwind (adds time), Negative impact = tailwind (saves time)
        if abs(wind_impact_minutes) < 1:
            wind_summary = "Minimal wind impact"
        elif wind_impact_minutes < 0:
            wind_summary = f"Tailwind saves ~{abs(wind_impact_minutes):.0f} minutes"
        else:
            wind_summary = f"Headwind adds ~{abs(wind_impact_minutes):.0f} minutes"

        return {
            'total_time_seconds': total_time,
            'total_time_hours': total_time / 3600,
            'total_time_minutes': total_time / 60,
            'total_time_formatted': time_formatted,
            'total_distance_km': total_distance,
            'avg_speed_kmh': (total_distance / (total_time / 3600)) if total_time > 0 else 0,
            'wind_impact_minutes': wind_impact_minutes,
            'wind_summary': wind_summary,
            'segments_detail': segment_details
        }

    def _calculate_bearing(self, lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        """Calculate bearing between two points in degrees"""
        lat1_rad = math.radians(lat1)
        lat2_rad = math.radians(lat2)
        delta_lon = math.radians(lon2 - lon1)

        x = math.sin(delta_lon) * math.cos(lat2_rad)
        y = math.cos(lat1_rad) * math.sin(lat2_rad) - math.sin(lat1_rad) * math.cos(lat2_rad) * math.cos(delta_lon)

        bearing = math.atan2(x, y)
        return (math.degrees(bearing) + 360) % 360

    def _interpolate_wind(self, distance_km: float, wind_samples: List[Dict]) -> Dict:
        """Interpolate wind data for a specific distance along route"""
        if not wind_samples:
            return {'wind_speed_kmh': 0, 'wind_direction_deg': 0}

        # Find samples before and after this distance
        before_sample = wind_samples[0]
        after_sample = wind_samples[-1]

        for i in range(len(wind_samples)):
            if wind_samples[i]['distance_km'] <= distance_km:
                before_sample = wind_samples[i]
            if wind_samples[i]['distance_km'] >= distance_km:
                after_sample = wind_samples[i]
                break

        # If at exact sample point, return that sample
        if before_sample == after_sample or before_sample['distance_km'] == after_sample['distance_km']:
            return {
                'wind_speed_kmh': before_sample['wind_speed_kmh'],
                'wind_direction_deg': before_sample['wind_direction_deg']
            }

        # Linear interpolation
        distance_range = after_sample['distance_km'] - before_sample['distance_km']
        weight = (distance_km - before_sample['distance_km']) / distance_range

        # Interpolate speed
        wind_speed = before_sample['wind_speed_kmh'] * (1 - weight) + after_sample['wind_speed_kmh'] * weight

        # Interpolate direction (circular interpolation)
        dir1 = math.radians(before_sample['wind_direction_deg'])
        dir2 = math.radians(after_sample['wind_direction_deg'])
        x = math.cos(dir1) * (1 - weight) + math.cos(dir2) * weight
        y = math.sin(dir1) * (1 - weight) + math.sin(dir2) * weight
        wind_direction = (math.degrees(math.atan2(y, x)) + 360) % 360

        return {
            'wind_speed_kmh': wind_speed,
            'wind_direction_deg': wind_direction
        }
