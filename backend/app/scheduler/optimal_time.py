from __future__ import annotations

import logging
from datetime import datetime, timedelta
import zoneinfo
from typing import List, Dict, Any
from app.models import Platform

logger = logging.getLogger(__name__)

class OptimalTimeCalculator:
    """Calculates optimal posting times for different platforms."""

    @staticmethod
    def get_optimal_times(platform: Platform, timezone_str: str) -> List[Dict[str, int]]:
        """
        Returns list of best posting times for a given platform based on industry research.
        Times are represented as day of week (0=Mon, 6=Sun) and hour/minute.
        """
        defaults = {
            Platform.YOUTUBE: [
                {"day": 1, "hour": 14, "minute": 0}, # Tue 2pm
                {"day": 2, "hour": 15, "minute": 0}, # Wed 3pm
                {"day": 3, "hour": 16, "minute": 0}, # Thu 4pm
                {"day": 4, "hour": 12, "minute": 0}, # Fri 12pm
                {"day": 4, "hour": 15, "minute": 0}, # Fri 3pm
            ],
            Platform.TIKTOK: [
                {"day": 1, "hour": 9, "minute": 0},  # Tue 9am
                {"day": 3, "hour": 12, "minute": 0}, # Thu 12pm
                {"day": 4, "hour": 5, "minute": 0},  # Fri 5am
            ],
            Platform.TWITTER: [
                {"day": 0, "hour": 9, "minute": 0},  # Mon 9am
                {"day": 1, "hour": 12, "minute": 30},# Tue 12:30pm
                {"day": 2, "hour": 9, "minute": 0},  # Wed 9am
                {"day": 3, "hour": 12, "minute": 30},# Thu 12:30pm
                {"day": 4, "hour": 9, "minute": 0},  # Fri 9am
            ],
            # Fallback for others
            "default": [
                {"day": 2, "hour": 12, "minute": 0},
            ]
        }
        
        return defaults.get(platform, defaults["default"])

    @staticmethod
    def suggest_schedule(platform: Platform, count: int, start_date: datetime, timezone_str: str) -> List[datetime]:
        """
        Suggests N optimal posting times starting from a date.
        Times are returned as timezone-aware datetime objects.
        """
        tz = zoneinfo.ZoneInfo(timezone_str)
        # Ensure start_date is timezone-aware
        if start_date.tzinfo is None:
            start_date = start_date.replace(tzinfo=tz)
        else:
            start_date = start_date.astimezone(tz)
            
        optimal_patterns = OptimalTimeCalculator.get_optimal_times(platform, timezone_str)
        
        suggestions = []
        current_date = start_date
        
        max_days_to_search = 365 
        
        while len(suggestions) < count and (current_date - start_date).days < max_days_to_search:
            current_day_of_week = current_date.weekday()
            
            for pattern in optimal_patterns:
                if pattern["day"] == current_day_of_week:
                    suggested_time = current_date.replace(
                        hour=pattern["hour"], 
                        minute=pattern["minute"], 
                        second=0, 
                        microsecond=0
                    )
                    
                    if suggested_time > start_date and suggested_time not in suggestions:
                        suggestions.append(suggested_time)
                        if len(suggestions) >= count:
                            break
            
            # Move to next day
            current_date = (current_date + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
            
        suggestions.sort()
        return suggestions[:count]

    @staticmethod
    async def analyze_historical_performance(platform: Platform, db_session: Any) -> Dict[str, Any]:
        """
        Stub for analyzing historical post performance data.
        Will analyze past engagement metrics to determine account-specific optimal times.
        """
        logger.info(f"Analyzing historical performance for {platform} - Not yet implemented")
        return {}
