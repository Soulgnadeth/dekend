from django.shortcuts import render
from rest_framework import viewsets, generics, permissions
from rest_framework.response import Response
from rest_framework_simplejwt.tokens import RefreshToken
from .models import Intern, Education, Training, WorkExperience, User
from .serializers import (
    InternSerializer, EducationSerializer, TrainingSerializer, 
    WorkExperienceSerializer, RegisterSerializer, UserSerializer
)
from rest_framework.views import APIView
from rest_framework import status
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.decorators import permission_classes, authentication_classes, action
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi
from rest_framework_simplejwt.views import TokenObtainPairView
from django.db.models import Q

class InternViewSet(viewsets.ModelViewSet):
    queryset = Intern.objects.all()
    serializer_class = InternSerializer
    permission_classes = [IsAuthenticated]

    @swagger_auto_schema(
        manual_parameters=[
            openapi.Parameter(
                'q',
                openapi.IN_QUERY,
                description='ค้นหาจากชื่อ, มหาวิทยาลัย, หรือสาขา',
                type=openapi.TYPE_STRING
            )
        ],
        responses={
            200: InternSerializer(many=True)
        }
    )
    @action(detail=False, methods=['get'])
    def search(self, request):
        query = request.query_params.get('q', '')
        if query:
            # ค้นหาจากตาราง Intern
            intern_results = Intern.objects.filter(
                Q(first_name__icontains=query) |
                Q(last_name__icontains=query) |
                # เชื่อมกับตาราง Education ผ่าน user
                Q(user__education_profile__institution_name__icontains=query) |
                Q(user__education_profile__field_of_study__icontains=query)
            ).distinct()
            
            serializer = self.get_serializer(intern_results, many=True)
            return Response(serializer.data)
        return Response([])

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return Intern.objects.none()
        return Intern.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

    @action(detail=False, methods=['get'], url_path='by-user/(?P<user_id>[^/.]+)')
    def get_by_user(self, request, user_id=None):
        """
        Get Intern by user_id added by Toulpc
        """
        try:
            intern = Intern.objects.get(user__id=user_id)
        except Intern.DoesNotExist:
            return Response({'detail': 'Intern not found'}, status=status.HTTP_404_NOT_FOUND)

        serializer = self.get_serializer(intern)
        return Response(serializer.data)        

class EducationViewSet(viewsets.ModelViewSet):
    queryset = Education.objects.all()
    serializer_class = EducationSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return Education.objects.none()
        return Education.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

    @action(detail=False, methods=['get'], url_path='by-user/(?P<user_id>[^/.]+)')
    def get_by_user(self, request, user_id=None):
        """
        Get Education by user_id added by Toulpc
        """
        try:
            education = Education.objects.get(user__id=user_id)
        except Education.DoesNotExist:
            return Response({'detail': 'Education not found'}, status=status.HTTP_404_NOT_FOUND)

        serializer = self.get_serializer(education)
        return Response(serializer.data)          

class TrainingViewSet(viewsets.ModelViewSet):
    queryset = Training.objects.all()
    serializer_class = TrainingSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return Training.objects.none()
        return Training.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

class WorkExperienceViewSet(viewsets.ModelViewSet):
    queryset = WorkExperience.objects.all()
    serializer_class = WorkExperienceSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return WorkExperience.objects.none()
        return WorkExperience.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

class RegisterView(generics.CreateAPIView):
    queryset = User.objects.all()
    permission_classes = (AllowAny,)
    serializer_class = RegisterSerializer

class LogoutView(APIView):
    permission_classes = [IsAuthenticated]
    
    @swagger_auto_schema(
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            required=['refresh'],
            properties={
                'refresh': openapi.Schema(
                    type=openapi.TYPE_STRING,
                    description='Refresh token ที่ได้จากการ login'
                )
            }
        ),
        responses={
            204: 'Logout successful',
            400: 'Bad request - Invalid refresh token'
        },
        operation_description="Logout และเพิ่ม refresh token เข้า blacklist"
    )
    def post(self, request, *args, **kwargs):
        try:
            refresh_token = request.data["refresh"]
            token = RefreshToken(refresh_token)
            token.blacklist()
            return Response(status=status.HTTP_204_NO_CONTENT)
        except Exception as e:
            return Response(
                {"error": str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )

class LoginView(TokenObtainPairView):
    @swagger_auto_schema(
        responses={
            200: openapi.Response(
                description="Login successful",
                schema=openapi.Schema(
                    type=openapi.TYPE_OBJECT,
                    properties={
                        'access': openapi.Schema(type=openapi.TYPE_STRING),
                        'refresh': openapi.Schema(type=openapi.TYPE_STRING),
                        'user': openapi.Schema(type=openapi.TYPE_OBJECT)
                    }
                )
            )
        }
    )
    def post(self, request, *args, **kwargs):
        response = super().post(request, *args, **kwargs)
        token = response.data
        user = User.objects.get(username=request.data['username'])
        user_serializer = UserSerializer(user)
        
        response.data = {
            'access': token['access'],
            'refresh': token['refresh'],
            'user': user_serializer.data
        }
        
        return response