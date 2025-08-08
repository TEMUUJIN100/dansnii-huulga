from rest_framework import serializers

class UploadFileSerializer(serializers.Serializer):
    file = serializers.ListField(
        child=serializers.FileField(),
        allow_empty=False
    )
