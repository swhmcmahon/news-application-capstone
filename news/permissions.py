from rest_framework import permissions


class ArticlePermission(permissions.BasePermission):
    """
    - Anyone authenticated can read (list is filtered to approved articles
      by the view; retrieve of an unapproved article is gated below).
    - Only journalists can create.
    - Only journalists (their own articles) or editors (any article) can
      update or delete. Whether an update may *approve* an article is
      enforced in ArticleSerializer.validate, since that's a field-level
      rule ("only editors can approve"), not an object-level one.
    """

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        if request.method == 'POST':
            return request.user.is_journalist()
        return True

    def has_object_permission(self, request, view, obj):
        user = request.user
        if request.method in permissions.SAFE_METHODS:
            return (
                obj.approved or obj.author_id == user.id
                or user.is_editor() or user.is_staff
            )
        if user.is_editor():
            return True
        if user.is_journalist():
            return obj.author_id == user.id
        return False


class NewsletterPermission(permissions.BasePermission):
    """
    Readers can only view. Only journalists can create - editors have no
    add_newsletter permission in the task's group permissions table, so
    they may edit/delete existing newsletters but not create new ones.
    """

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        if request.method in permissions.SAFE_METHODS:
            return True
        if request.method == 'POST':
            return request.user.is_journalist()
        return request.user.is_journalist() or request.user.is_editor()

    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS:
            return True
        user = request.user
        if user.is_editor():
            return True
        return user.is_journalist() and obj.author_id == user.id
