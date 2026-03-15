"""
GPX File Generator
Creates GPX files from route data for import into Strava/Komoot/Garmin
"""

from datetime import datetime
from typing import List, Dict
import xml.etree.ElementTree as ET
from xml.dom import minidom


class GPXGenerator:
    """Generates GPX 1.1 format files from route data"""

    def __init__(self):
        self.gpx_version = "1.1"
        self.creator = "Bikepacking Route Optimizer"

    def create_gpx(self, route_data: Dict, name: str = "Bikepacking Route") -> str:
        """
        Create GPX XML string from route data

        Args:
            route_data: Route analysis dict with 'points' field
            name: Route name

        Returns:
            GPX XML string
        """
        # Create root element
        gpx = ET.Element('gpx', {
            'version': self.gpx_version,
            'creator': self.creator,
            'xmlns': 'http://www.topografix.com/GPX/1/1',
            'xmlns:xsi': 'http://www.w3.org/2001/XMLSchema-instance',
            'xsi:schemaLocation': 'http://www.topografix.com/GPX/1/1 http://www.topografix.com/GPX/1/1/gpx.xsd'
        })

        # Add metadata
        metadata = ET.SubElement(gpx, 'metadata')
        ET.SubElement(metadata, 'name').text = name
        ET.SubElement(metadata, 'time').text = datetime.utcnow().isoformat() + 'Z'

        # Add description with route stats
        desc = self._create_description(route_data)
        ET.SubElement(metadata, 'desc').text = desc

        # Create track
        trk = ET.SubElement(gpx, 'trk')
        ET.SubElement(trk, 'name').text = name
        ET.SubElement(trk, 'type').text = 'cycling'

        # Add track segment
        trkseg = ET.SubElement(trk, 'trkseg')

        # Add track points
        points = route_data.get('points', [])
        for point in points:
            lon, lat, ele = point[0], point[1], point[2] if len(point) > 2 else 0

            trkpt = ET.SubElement(trkseg, 'trkpt', {
                'lat': f"{lat:.6f}",
                'lon': f"{lon:.6f}"
            })
            ET.SubElement(trkpt, 'ele').text = f"{ele:.1f}"

        # Pretty print XML
        xml_str = ET.tostring(gpx, encoding='unicode')
        dom = minidom.parseString(xml_str)
        return dom.toprettyxml(indent="  ")

    def _create_description(self, route_data: Dict) -> str:
        """Create route description with stats"""
        desc_parts = []

        if 'distance_km' in route_data:
            desc_parts.append(f"Distance: {route_data['distance_km']} km")

        if 'time_hours' in route_data:
            hours = int(route_data['time_hours'])
            minutes = int((route_data['time_hours'] - hours) * 60)
            desc_parts.append(f"Estimated time: {hours}h {minutes}m")

        if 'elevation_gain_m' in route_data:
            desc_parts.append(f"Elevation gain: {route_data['elevation_gain_m']} m")

        if 'avg_speed_kmh' in route_data:
            desc_parts.append(f"Avg speed: {route_data['avg_speed_kmh']} km/h")

        if 'route_type' in route_data:
            desc_parts.append(f"Surface: {route_data['route_type']}")

        if 'surface_breakdown' in route_data:
            breakdown = ', '.join([f"{k}: {v}%" for k, v in route_data['surface_breakdown'].items()])
            desc_parts.append(f"Surface mix: {breakdown}")

        if 'wind_impact' in route_data:
            desc_parts.append(f"Wind: {route_data['wind_impact']}")

        if 'savings' in route_data:
            savings = route_data['savings']
            desc_parts.append(f"\nSavings vs road route: {savings['distance_km']} km, {savings['time_minutes']:.0f} min")

        return ' | '.join(desc_parts)

    def save_gpx(self, route_data: Dict, filename: str, name: str = "Bikepacking Route"):
        """
        Save GPX file to disk

        Args:
            route_data: Route analysis dict
            filename: Output filename
            name: Route name
        """
        gpx_content = self.create_gpx(route_data, name)

        with open(filename, 'w', encoding='utf-8') as f:
            f.write(gpx_content)

        return filename
