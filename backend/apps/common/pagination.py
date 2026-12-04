from rest_framework.pagination import PageNumberPagination

from .responses import api_success


class NextCarePageNumberPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100

    def get_paginated_response(self, data):
        pagination_meta = {
            "page": self.page.number,
            "page_size": self.get_page_size(self.request),
            "count": self.page.paginator.count,
            "total_pages": self.page.paginator.num_pages,
            "next": self.get_next_link(),
            "previous": self.get_previous_link(),
        }
        return api_success(
            data,
            request=self.request,
            pagination=pagination_meta,
            links={
                "next": self.get_next_link(),
                "previous": self.get_previous_link(),
            },
        )
