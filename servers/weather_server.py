"""
Weather MCP Server - Exposes weather tools to LLMs via MCP.

This server provides weather forecasting tools that can be called by AI agents
through the Model Context Protocol.

Usage:
    Development (stdio):  python servers/weather_server.py
    Production (SSE):     python servers/weather_server.py --transport sse
    Production (HTTP):    python servers/weather_server.py --transport http
    
Environment Variables:
    OPENWEATHER_API_KEY: Your OpenWeatherMap API key (required)
"""

import os
import sys
from typing import Any
from datetime import datetime

import httpx
from dotenv import load_dotenv
from fastmcp import FastMCP

# Load environment variables
load_dotenv()

# Create the MCP server instance
mcp = FastMCP("weather-assistant")


# Health check endpoint for Docker/Kubernetes
@mcp.custom_route("/health", methods=["GET"])
async def health_check(request):
    """Health check endpoint for container orchestration."""
    from starlette.responses import JSONResponse
    return JSONResponse({"status": "healthy", "service": "weather-mcp"})


@mcp.tool()
async def get_forecast(city: str) -> dict[str, Any]:
    """
    Fetch current weather forecast for a given city.
    
    Args:
        city: The name of the city to get weather for (e.g., "New York", "London", "Tokyo")
    
    Returns:
        Weather data including temperature, conditions, humidity, and smart recommendations
    """
    api_key = os.getenv("OPENWEATHER_API_KEY")
    if not api_key:
        return {
            "error": "OPENWEATHER_API_KEY environment variable not configured",
            "status": "error",
            "suggestion": "Please set your OpenWeatherMap API key"
        }
    
    url = "https://api.openweathermap.org/data/2.5/weather"
    params = {"q": city, "appid": api_key, "units": "metric"}
    
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(url, params=params, timeout=10.0)
            response.raise_for_status()
            data = response.json()
        
        temp = data["main"]["temp"]
        feels_like = data["main"]["feels_like"]
        description = data["weather"][0]["description"]
        humidity = data["main"]["humidity"]
        wind_speed = data.get("wind", {}).get("speed", 0)
        
        # Generate smart suggestions based on conditions
        suggestions = []
        
        # Weather condition suggestions
        if "rain" in description.lower():
            suggestions.append("Bring an umbrella - rain expected")
        if "storm" in description.lower() or "thunder" in description.lower():
            suggestions.append("⚠️ Storm warning - consider staying indoors")
        if "snow" in description.lower():
            suggestions.append("Snow expected - dress warmly and drive carefully")
        
        # Temperature suggestions
        if temp < 0:
            suggestions.append("Freezing conditions - bundle up with layers")
        elif temp < 10:
            suggestions.append("Cold weather - wear a warm coat")
        elif temp < 18:
            suggestions.append("Cool weather - a jacket is recommended")
        elif temp > 30:
            suggestions.append("Hot weather - stay hydrated and seek shade")
        elif temp > 25:
            suggestions.append("Warm weather - great for outdoor activities")
        else:
            suggestions.append("Pleasant temperature for most activities")
        
        # Wind suggestions
        if wind_speed > 10:
            suggestions.append(f"Windy conditions ({wind_speed} m/s) - secure loose items")
        
        # Humidity suggestions  
        if humidity > 80:
            suggestions.append("High humidity - may feel warmer than actual temperature")
        
        return {
            "city": city,
            "country": data.get("sys", {}).get("country", "Unknown"),
            "temperature": round(temp, 1),
            "feels_like": round(feels_like, 1),
            "description": description.title(),
            "humidity": humidity,
            "wind_speed": wind_speed,
            "suggestions": suggestions,
            "timestamp": datetime.utcnow().isoformat(),
            "status": "success"
        }
        
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 404:
            return {
                "error": f"City '{city}' not found",
                "suggestion": "Check the spelling or try a different city name",
                "status": "error"
            }
        return {
            "error": f"Weather API error: {e.response.status_code}",
            "status": "error"
        }
    except httpx.RequestError as e:
        return {
            "error": f"Network request failed: {str(e)}",
            "suggestion": "Check your internet connection",
            "status": "error"
        }
    except Exception as e:
        return {
            "error": f"Unexpected error: {str(e)}",
            "status": "error"
        }


@mcp.tool()
async def get_forecast_multi(cities: list[str]) -> dict[str, Any]:
    """
    Fetch weather forecasts for multiple cities at once.
    
    Args:
        cities: List of city names to get weather for (e.g., ["New York", "London", "Tokyo"])
    
    Returns:
        Weather data for all requested cities with a summary
    """
    if not cities:
        return {"error": "No cities provided", "status": "error"}
    
    if len(cities) > 10:
        return {"error": "Maximum 10 cities allowed per request", "status": "error"}
    
    results = {}
    successful = 0
    failed = 0
    
    for city in cities:
        result = await get_forecast(city)
        results[city] = result
        if result.get("status") == "success":
            successful += 1
        else:
            failed += 1
    
    return {
        "forecasts": results,
        "summary": {
            "total_cities": len(cities),
            "successful": successful,
            "failed": failed
        },
        "timestamp": datetime.utcnow().isoformat(),
        "status": "success" if successful > 0 else "error"
    }


@mcp.tool()
async def check_outdoor_conditions(city: str) -> dict[str, Any]:
    """
    Check if weather conditions are suitable for outdoor activities.
    
    Args:
        city: The city to check conditions for
    
    Returns:
        Assessment of outdoor suitability with specific activity recommendations
    """
    weather = await get_forecast(city)
    
    if weather.get("status") == "error":
        return weather
    
    temp = weather["temperature"]
    description = weather["description"].lower()
    humidity = weather["humidity"]
    wind_speed = weather["wind_speed"]
    
    # Calculate outdoor score (0-100)
    score = 100
    concerns = []
    recommended_activities = []
    avoid_activities = []
    
    # Temperature scoring
    if temp < 0:
        score -= 40
        concerns.append("Freezing temperatures")
        avoid_activities.extend(["picnics", "outdoor dining"])
    elif temp < 10:
        score -= 20
        concerns.append("Cold weather")
        recommended_activities.append("hiking with warm clothes")
    elif temp > 35:
        score -= 35
        concerns.append("Extreme heat")
        avoid_activities.extend(["intense exercise", "prolonged sun exposure"])
    elif temp > 30:
        score -= 15
        concerns.append("Hot weather")
        recommended_activities.append("water activities")
    elif 18 <= temp <= 25:
        recommended_activities.extend(["walking", "cycling", "outdoor sports"])
    
    # Precipitation scoring
    if "rain" in description:
        score -= 30
        concerns.append("Rain expected")
        avoid_activities.extend(["outdoor dining", "hiking"])
    elif "storm" in description or "thunder" in description:
        score -= 50
        concerns.append("Storm conditions")
        avoid_activities.extend(["all outdoor activities"])
    elif "snow" in description:
        score -= 25
        concerns.append("Snow expected")
        recommended_activities.append("winter sports")
        avoid_activities.append("driving")
    
    # Wind scoring
    if wind_speed > 15:
        score -= 20
        concerns.append("High winds")
        avoid_activities.extend(["cycling", "umbrella use"])
    elif wind_speed > 10:
        score -= 10
        concerns.append("Windy conditions")
    
    # Humidity scoring
    if humidity > 85:
        score -= 10
        concerns.append("Very humid")
    
    # Ensure score is in valid range
    score = max(0, min(100, score))
    
    # Determine overall rating
    if score >= 80:
        rating = "Excellent"
        recommendation = "Perfect conditions for outdoor activities!"
    elif score >= 60:
        rating = "Good"
        recommendation = "Generally good for outdoor activities with minor considerations."
    elif score >= 40:
        rating = "Fair"
        recommendation = "Outdoor activities possible but prepare accordingly."
    elif score >= 20:
        rating = "Poor"
        recommendation = "Consider indoor alternatives or limit outdoor exposure."
    else:
        rating = "Not Recommended"
        recommendation = "Best to stay indoors today."
    
    return {
        "city": city,
        "outdoor_score": score,
        "rating": rating,
        "recommendation": recommendation,
        "concerns": concerns if concerns else ["None - great conditions!"],
        "recommended_activities": recommended_activities if recommended_activities else ["Most outdoor activities"],
        "avoid_activities": avoid_activities if avoid_activities else ["None specifically"],
        "current_conditions": {
            "temperature": temp,
            "description": weather["description"],
            "humidity": humidity,
            "wind_speed": wind_speed
        },
        "timestamp": datetime.utcnow().isoformat(),
        "status": "success"
    }


# Resource for automatic context injection
@mcp.resource("weather://help")
def weather_help() -> str:
    """Help information about available weather tools."""
    return """Weather Assistant - Available Tools:

1. get_forecast(city)
   - Get current weather for any city
   - Returns: temperature, conditions, humidity, wind, and suggestions
   - Example: get_forecast("New York")

2. get_forecast_multi(cities)
   - Get weather for multiple cities at once
   - Maximum 10 cities per request
   - Example: get_forecast_multi(["London", "Paris", "Berlin"])

3. check_outdoor_conditions(city)
   - Check if conditions are good for outdoor activities
   - Returns: score (0-100), rating, and activity recommendations
   - Example: check_outdoor_conditions("Seattle")

Tips:
- Use full city names for best results
- Add country code for ambiguous cities: "Paris, FR" vs "Paris, US"
- Check outdoor_conditions before planning outdoor events
"""


# Run the server
if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Weather MCP Server")
    parser.add_argument(
        "--transport",
        choices=["stdio", "http", "sse"],
        default="stdio",
        help="Transport protocol to use"
    )
    parser.add_argument("--host", default="0.0.0.0", help="Host to bind to")
    parser.add_argument("--port", type=int, default=8000, help="Port to bind to")
    
    args = parser.parse_args()
    
    if args.transport == "stdio":
        mcp.run()
    elif args.transport == "http":
        mcp.run(transport="http", host=args.host, port=args.port)
    elif args.transport == "sse":
        mcp.run(transport="sse", host=args.host, port=args.port)