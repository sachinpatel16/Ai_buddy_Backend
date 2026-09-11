# app/tools/analyst_tool.py

import json
from langchain.tools import tool

from pydantic import BaseModel, Field

_DATA_CACHE = {}


class DataSummaryInput(BaseModel):
    data_json: str = Field(
        ...,
        description="A JSON-formatted string representing a numerical dataset (list of numbers).",
    )


@tool(args_schema=DataSummaryInput)
def data_summary(data_json: str):
    """
    Parses a JSON string representing a dataset and returns a summary.
    Useful for quick statistical overviews.
    """
    cache_key = f"data_summary:{data_json.strip()}"
    if cache_key in _DATA_CACHE:
        prev = _DATA_CACHE[cache_key]
        return {
            "warning": "⚠️ [LOOP GUARD] You have already analyzed this exact dataset. DO NOT call data_summary again. Synthesize your final response using previous results.",
            "previous_result": prev
        }

    try:
        data = json.loads(data_json)
        if isinstance(data, list) and all(isinstance(x, (int, float)) for x in data):
            res = {
                "count": len(data),
                "mean": sum(data) / len(data),
                "min": min(data),
                "max": max(data)
            }
            _DATA_CACHE[cache_key] = res
            return res
        res = "Could not summarize data format."
        _DATA_CACHE[cache_key] = res
        return res
    except Exception as e:
        err = f"Error parsing data: {str(e)}"
        _DATA_CACHE[cache_key] = err
        return err


class AnalystTool:
    def __init__(self):
        self.data_summary = data_summary
