from rest_framework.negotiation import DefaultContentNegotiation


class PrivateImageNegotiation(DefaultContentNegotiation):
    """FileResponse sets its own MIME type. Errors still render as JSON.

    DRF's JSON-only negotiation would otherwise reject Accept: image/* before
    an owner-checked binary image action can return its FileResponse.
    """
    def select_renderer(self, request, renderers, format_suffix=None):
        return renderers[0], renderers[0].media_type
