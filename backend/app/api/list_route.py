"""Page an already authorized, response-model-filtered legacy collection."""

import json

from fastapi import HTTPException
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute


class CollectionRoute(APIRoute):
    def get_route_handler(self):
        original = super().get_route_handler()

        async def handle(request):
            params = request.query_params
            if request.method != "GET" or "list_page" not in params:
                return await original(request)
            try:
                page = int(params["list_page"])
                limit = int(params.get("list_limit", "15"))
                if page < 1 or not 1 <= limit <= 100:
                    raise ValueError
            except ValueError:
                raise HTTPException(422, "Invalid page or size")
            response = await original(request)
            if response.media_type != "application/json" or response.status_code != 200:
                return response
            rows = json.loads(response.body)
            key = params.get("collection")
            if isinstance(rows, dict) and key:
                if key == "people" and "faculty" in rows and "students" in rows:
                    rows = rows["faculty"] + rows["students"]
                else:
                    rows = rows.get(key)
            if not isinstance(rows, list) or any(
                not isinstance(row, dict) for row in rows
            ):
                raise HTTPException(422, "Choose a list")
            scheme = params.get("scheme")
            if scheme:
                rows = [
                    row
                    for row in rows
                    if str(row.get("semester") or row.get("category")) == scheme
                ]
            query = params.get("list_search", "").strip().casefold()
            field = params.get("filter_field")
            choice = params.get("filter_value")
            if field:
                rows = [row for row in rows if str(row.get(field)) == choice]
            if query:
                rows = [
                    row
                    for row in rows
                    if any(
                        query in str(v).casefold()
                        for v in row.values()
                        if v is not None
                    )
                ]
            if params.get("format") == "csv":
                from app.api.routes.campus_management import csv_response

                columns = list(
                    dict.fromkeys(
                        k
                        for row in rows
                        for k in row
                        if not isinstance(row[k], (list, dict))
                    )
                )
                return csv_response(
                    "records.csv",
                    columns,
                    ([row.get(k) for k in columns] for row in rows),
                )
            facets = {
                k: sorted({str(item[k]) for item in rows if item.get(k) is not None})
                for k in (
                    "status",
                    "category",
                    "payment_status",
                    "grievance_status",
                    "material_type",
                    "semester_number",
                    "section",
                    "designation",
                    "active",
                    "is_active",
                )
                if any(row.get(k) is not None for row in rows)
            }
            average = (
                sum((row.get("cgpa") or 0) for row in rows) / len(rows)
                if rows and "cgpa" in rows[0]
                else None
            )
            offset = (page - 1) * limit
            return JSONResponse(
                {
                    "items": rows[offset : offset + limit],
                    "total": len(rows),
                    "facets": facets,
                    "average": average,
                },
                headers={"Cache-Control": "no-store"},
            )

        return handle
