# Bootstrap embeds small SVG controls as data images. All network loads stay local.
POLICY = (
    "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
    "object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
)


def content_security_policy(get_response):
    def middleware(request):
        response = get_response(request)
        response['Content-Security-Policy'] = POLICY
        return response

    return middleware
