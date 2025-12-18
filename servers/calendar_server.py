# servers/calendar_server.py
"""
Calendar MCP Server - Exposes calendar tools to LLMs via MCP.

#Usage:
#    Development:  fastmcp dev servers/calendar_server.py
#    Production:   python servers/calendar_server.py --transport http --port 8001
"""

import os
from typing import Any
from datetime import datetime, timedelta
from fastmcp import FastMCP

# Create the MCP server
mcp = FastMCP("calendar-assistant")


# Health check endpoint for Docker/Kubernetes
@mcp.custom_route("/health", methods=["GET"])
async def health_check(request):
    """Health check endpoint for container orchestration."""
    from starlette.responses import JSONResponse
    return JSONResponse({"status": "healthy", "service": "calendar-mcp"})

# Mock calendar data - In production, replace with real API integration
# Keys are dates in YYYY-MM-DD format
MOCK_EVENTS: dict[str, list[dict[str, Any]]] = {}

def _generate_mock_data() -> dict[str, list[dict[str, Any]]]:
    """Generate mock calendar data for the next 7 days."""
    today = datetime.now()
    events = {}
    
    # Today's events
    today_str = today.strftime("%Y-%m-%d")
    events[today_str] = [
        {
            "id": "evt_001",
            "time": "09:00",
            "end_time": "09:30",
            "title": "Team standup",
            "location": "Conference Room A",
            "type": "meeting",
            "outdoor": False,
            "attendees": ["team@company.com"]
        },
        {
            "id": "evt_002",
            "time": "11:00",
            "end_time": "12:00",
            "title": "Project review",
            "location": "Zoom",
            "type": "meeting",
            "outdoor": False,
            "attendees": ["manager@company.com", "team@company.com"]
        },
        {
            "id": "evt_003",
            "time": "14:00",
            "end_time": "15:00",
            "title": "Client presentation",
            "location": "Client Office",
            "type": "meeting",
            "outdoor": False,
            "attendees": ["client@external.com"]
        },
        {
            "id": "evt_004",
            "time": "18:00",
            "end_time": "19:00",
            "title": "Evening jog",
            "location": "Central Park",
            "type": "personal",
            "outdoor": True,
            "attendees": []
        }
    ]
    
    # Tomorrow's events
    tomorrow = today + timedelta(days=1)
    tomorrow_str = tomorrow.strftime("%Y-%m-%d")
    events[tomorrow_str] = [
        {
            "id": "evt_005",
            "time": "10:00",
            "end_time": "11:30",
            "title": "Strategy meeting",
            "location": "Boardroom",
            "type": "meeting",
            "outdoor": False,
            "attendees": ["leadership@company.com"]
        },
        {
            "id": "evt_006",
            "time": "13:00",
            "end_time": "14:00",
            "title": "Lunch with Alex",
            "location": "Outdoor Café",
            "type": "personal",
            "outdoor": True,
            "attendees": ["alex@friend.com"]
        },
        {
            "id": "evt_007",
            "time": "16:00",
            "end_time": "17:00",
            "title": "Code review",
            "location": "Remote",
            "type": "work",
            "outdoor": False,
            "attendees": ["dev-team@company.com"]
        }
    ]
    
    # Day after tomorrow
    day_after = today + timedelta(days=2)
    day_after_str = day_after.strftime("%Y-%m-%d")
    events[day_after_str] = [
        {
            "id": "evt_008",
            "time": "09:30",
            "end_time": "10:30",
            "title": "Morning yoga",
            "location": "Rooftop Garden",
            "type": "personal",
            "outdoor": True,
            "attendees": []
        },
        {
            "id": "evt_009",
            "time": "14:00",
            "end_time": "16:00",
            "title": "Workshop presentation",
            "location": "Training Center",
            "type": "work",
            "outdoor": False,
            "attendees": ["workshop-attendees@company.com"]
        }
    ]
    
    return events

# Initialize mock data
MOCK_EVENTS = _generate_mock_data()


async def _get_events_for_date(date: str) -> dict[str, Any]:
    """
    Internal helper to get events for a date.
    Used by multiple tools to avoid calling tool from tool.
    """
    # Validate date format
    try:
        parsed_date = datetime.strptime(date, "%Y-%m-%d")
    except ValueError:
        return {
            "error": "Invalid date format. Please use YYYY-MM-DD (e.g., '2025-12-08')",
            "status": "error"
        }
    
    events = MOCK_EVENTS.get(date, [])
    
    # Calculate some useful metadata
    outdoor_events = [e for e in events if e.get("outdoor", False)]
    meetings = [e for e in events if e.get("type") == "meeting"]
    
    return {
        "date": date,
        "day_of_week": parsed_date.strftime("%A"),
        "events": events,
        "summary": {
            "total_events": len(events),
            "meetings": len(meetings),
            "outdoor_events": len(outdoor_events),
            "has_outdoor_events": len(outdoor_events) > 0
        },
        "status": "success"
    }


@mcp.tool()
async def check_events(date: str) -> dict[str, Any]:
    """
    Check calendar events for a specific date.
    
    Args:
        date: Date in YYYY-MM-DD format (e.g., "2025-12-08")
    
    Returns:
        List of events for the specified date with details
    """
    return await _get_events_for_date(date)


@mcp.tool()
async def check_events_range(start_date: str, end_date: str) -> dict[str, Any]:
    """
    Check calendar events for a date range.
    
    Args:
        start_date: Start date in YYYY-MM-DD format
        end_date: End date in YYYY-MM-DD format
    
    Returns:
        Events for all dates in the range
    """
    try:
        start = datetime.strptime(start_date, "%Y-%m-%d")
        end = datetime.strptime(end_date, "%Y-%m-%d")
    except ValueError:
        return {
            "error": "Invalid date format. Please use YYYY-MM-DD",
            "status": "error"
        }
    
    if end < start:
        return {
            "error": "End date must be after start date",
            "status": "error"
        }
    
    if (end - start).days > 30:
        return {
            "error": "Date range cannot exceed 30 days",
            "status": "error"
        }
    
    all_events = {}
    total_events = 0
    total_outdoor = 0
    current = start
    
    while current <= end:
        date_str = current.strftime("%Y-%m-%d")
        events = MOCK_EVENTS.get(date_str, [])
        if events:
            all_events[date_str] = events
            total_events += len(events)
            total_outdoor += len([e for e in events if e.get("outdoor", False)])
        current += timedelta(days=1)
    
    return {
        "start_date": start_date,
        "end_date": end_date,
        "events_by_date": all_events,
        "summary": {
            "total_events": total_events,
            "days_with_events": len(all_events),
            "total_outdoor_events": total_outdoor
        },
        "status": "success"
    }


@mcp.tool()
async def get_outdoor_events(date: str) -> dict[str, Any]:
    """
    Get only outdoor events for a specific date.
    
    Useful for checking which events might be affected by weather conditions.
    
    Args:
        date: Date in YYYY-MM-DD format
    
    Returns:
        List of outdoor events that may be weather-dependent
    """
    result = await _get_events_for_date(date)
    
    if result.get("status") == "error":
        return result
    
    events = result.get("events", [])
    outdoor_events = [e for e in events if e.get("outdoor", False)]
    
    return {
        "date": date,
        "outdoor_events": outdoor_events,
        "count": len(outdoor_events),
        "weather_sensitive": len(outdoor_events) > 0,
        "recommendation": (
            "Consider checking weather before these outdoor events"
            if outdoor_events
            else "No outdoor events scheduled - no weather concerns"
        ),
        "status": "success"
    }


@mcp.tool()
async def suggest_reschedule(
    event_title: str,
    reason: str,
    preferred_dates: list[str] | None = None
) -> dict[str, Any]:
    """
    Suggest rescheduling an event with alternative times.
    
    Args:
        event_title: Title of the event to reschedule
        reason: Reason for rescheduling (e.g., "bad weather", "conflict", "illness")
        preferred_dates: Optional list of preferred alternative dates (YYYY-MM-DD)
    
    Returns:
        Rescheduling suggestions with available time slots
    """
    # Find the event
    found_event = None
    found_date = None
    
    for date, events in MOCK_EVENTS.items():
        for event in events:
            if event["title"].lower() == event_title.lower():
                found_event = event
                found_date = date
                break
        if found_event:
            break
    
    if not found_event:
        return {
            "error": f"Event '{event_title}' not found in calendar",
            "suggestion": "Check the exact event title and try again",
            "status": "error"
        }
    
    # Generate alternative times
    alternatives = []
    base_date = datetime.strptime(found_date, "%Y-%m-%d")
    
    # Suggest times over the next 3 days
    for day_offset in range(1, 4):
        alt_date = base_date + timedelta(days=day_offset)
        alt_date_str = alt_date.strftime("%Y-%m-%d")
        
        # Check if this is a preferred date
        is_preferred = (
            preferred_dates and alt_date_str in preferred_dates
        )
        
        # Find available slots (simplified logic)
        available_times = ["09:00", "10:00", "14:00", "15:00", "16:00"]
        existing_times = [
            e["time"] for e in MOCK_EVENTS.get(alt_date_str, [])
        ]
        
        free_times = [t for t in available_times if t not in existing_times]
        
        if free_times:
            alternatives.append({
                "date": alt_date_str,
                "day": alt_date.strftime("%A"),
                "available_times": free_times[:3],  # Limit to 3 suggestions
                "is_preferred": is_preferred
            })
    
    return {
        "event": {
            "title": found_event["title"],
            "original_date": found_date,
            "original_time": found_event["time"],
            "location": found_event["location"]
        },
        "reason": reason,
        "alternatives": alternatives,
        "recommendation": (
            f"Based on '{reason}', we suggest moving '{event_title}' to one of the available slots above."
        ),
        "note": "In production, this would integrate with your calendar to actually reschedule the event.",
        "status": "success"
    }


@mcp.tool()
async def get_free_slots(date: str, duration_minutes: int = 60) -> dict[str, Any]:
    """
    Find available time slots on a given date.
    
    Args:
        date: Date to check in YYYY-MM-DD format
        duration_minutes: Required duration for the slot (default: 60)
    
    Returns:
        List of available time slots
    """
    try:
        parsed_date = datetime.strptime(date, "%Y-%m-%d")
    except ValueError:
        return {
            "error": "Invalid date format. Please use YYYY-MM-DD",
            "status": "error"
        }
    
    events = MOCK_EVENTS.get(date, [])
    
    # Define working hours (9 AM to 6 PM)
    working_start = 9 * 60  # 9:00 in minutes
    working_end = 18 * 60   # 18:00 in minutes
    
    # Convert events to blocked time ranges
    blocked_ranges = []
    for event in events:
        start_parts = event["time"].split(":")
        start_minutes = int(start_parts[0]) * 60 + int(start_parts[1])
        
        end_parts = event.get("end_time", event["time"]).split(":")
        end_minutes = int(end_parts[0]) * 60 + int(end_parts[1])
        
        # Add buffer time
        blocked_ranges.append((start_minutes - 15, end_minutes + 15))
    
    # Sort blocked ranges
    blocked_ranges.sort()
    
    # Find free slots
    free_slots = []
    current_time = working_start
    
    for block_start, block_end in blocked_ranges:
        if current_time + duration_minutes <= block_start:
            slot_start = f"{current_time // 60:02d}:{current_time % 60:02d}"
            slot_end = f"{block_start // 60:02d}:{(block_start) % 60:02d}"
            free_slots.append({
                "start": slot_start,
                "end": slot_end,
                "duration_available": block_start - current_time
            })
        current_time = max(current_time, block_end)
    
    # Check remaining time until end of day
    if current_time + duration_minutes <= working_end:
        slot_start = f"{current_time // 60:02d}:{current_time % 60:02d}"
        slot_end = f"{working_end // 60:02d}:{working_end % 60:02d}"
        free_slots.append({
            "start": slot_start,
            "end": slot_end,
            "duration_available": working_end - current_time
        })
    
    # Filter slots that meet minimum duration
    suitable_slots = [
        slot for slot in free_slots
        if slot["duration_available"] >= duration_minutes
    ]
    
    return {
        "date": date,
        "day": parsed_date.strftime("%A"),
        "requested_duration": duration_minutes,
        "available_slots": suitable_slots,
        "total_slots": len(suitable_slots),
        "status": "success"
    }


# Resources for automatic context injection
@mcp.resource("calendar://today")
def todays_schedule() -> str:
    """Today's calendar schedule (auto-injected into LLM context.)."""
    today = datetime.now().strftime("%Y-%m-%d")
    events = MOCK_EVENTS.get(today, [])
    
    if not events:
        return f"No events scheduled for today ({today})"
    
    lines = [f"📅 Today's Schedule ({today}):", ""]
    for event in events:
        outdoor_tag = " 🌳" if event.get("outdoor") else ""
        lines.append(
            f"• {event['time']} - {event['title']} @ {event['location']}{outdoor_tag}"
        )
    
    outdoor_count = len([e for e in events if e.get("outdoor")])
    if outdoor_count:
        lines.append("")
        lines.append(f"⚠️ {outdoor_count} outdoor event(s) - check weather!")
    
    return "\n".join(lines)


@mcp.resource("calendar://preferences")
def user_preferences() -> str:
    """User scheduling preferences (auto-injected into LLM context)."""
    return """📋 User Scheduling Preferences:

Working Hours: 9:00 AM - 6:00 PM (Monday-Friday)
Time Zone: Local time

Preferences:
• 15-minute buffer between meetings
• Lunch break: 12:00 PM - 1:00 PM (keep free when possible)
• Morning hours preferred for focused work
• Outdoor activities preferred in good weather
• Maximum 3 consecutive hours of meetings

Notification Settings:
• Remind 15 minutes before meetings
• Weather alerts for outdoor events
• Daily briefing at 7:00 AM
"""


@mcp.resource("calendar://help")
def calendar_help() -> str:
    """Help information about available calendar tools."""
    return """Calendar Assistant - Available Tools:

1. check_events(date)
   - Get all events for a specific date
   - Example: check_events("2025-12-08")

2. check_events_range(start_date, end_date)
   - Get events for a date range (max 30 days)
   - Example: check_events_range("2025-12-08", "2025-12-15")

3. get_outdoor_events(date)
   - Find outdoor events that may be affected by weather
   - Example: get_outdoor_events("2025-12-08")

4. suggest_reschedule(event_title, reason, preferred_dates)
   - Get rescheduling suggestions for an event
   - Example: suggest_reschedule("Evening jog", "rain expected", ["2025-12-09"])

5. get_free_slots(date, duration_minutes)
   - Find available time slots on a date
   - Example: get_free_slots("2025-12-08", 60)

Tips:
- Always use YYYY-MM-DD format for dates
- Check outdoor events before making weather-dependent plans
- Use suggest_reschedule when weather or conflicts arise
"""


# Run the server
if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Calendar MCP Server")
    parser.add_argument(
        "--transport",
        choices=["stdio", "http", "sse"],
        default="stdio",
        help="Transport protocol to use"
    )
    parser.add_argument("--host", default="0.0.0.0", help="Host to bind to")
    parser.add_argument("--port", type=int, default=8001, help="Port to bind to")
    
    args = parser.parse_args()
    
    if args.transport == "stdio":
        mcp.run()
    elif args.transport == "http":
        mcp.run(transport="http", host=args.host, port=args.port)
    elif args.transport == "sse":
        mcp.run(transport="sse", host=args.host, port=args.port)