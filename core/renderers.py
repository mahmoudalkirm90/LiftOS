from rest_framework.renderers import JSONRenderer


class LiftOSJSONRenderer(JSONRenderer):
    """
    Wraps all successful DRF responses in a unified envelope:
    {
        "success": true,
        "message": "...",
        "data": ...
    }
    """

    DEFAULT_MESSAGES = {
        "GET": "Data retrieved successfully.",
        "POST": "Resource created successfully.",
        "PUT": "Resource updated successfully.",
        "PATCH": "Resource updated successfully.",
        "DELETE": "Resource deleted successfully.",
    }

    def render(self, data, accepted_media_type=None, renderer_context=None):
        renderer_context = renderer_context or {}
        response = renderer_context.get("response")
        request = renderer_context.get("request")
        view = renderer_context.get("view")

        # HTTP 204 No Content must not include a response body
        if response is not None and response.status_code == 204:
            return b""

        # Skip wrapping if already formatted (e.g., from Exception Handler or Pagination)
        if isinstance(data, dict) and "success" in data:
            return super().render(data, accepted_media_type, renderer_context)

        # Skip wrapping for non-2xx responses (handled by custom_exception_handler)
        if response is not None and response.status_code >= 400:
            return super().render(data, accepted_media_type, renderer_context)

        # Determine message: custom view attribute > default per HTTP method
        method = request.method if request else "GET"
        message = getattr(view, "response_message", None) or self.DEFAULT_MESSAGES.get(
            method, "Success."
        )

        envelope = {
            "success": True,
            "message": message,
            "data": data,
        }
        return super().render(envelope, accepted_media_type, renderer_context)