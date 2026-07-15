from rest_framework.views import APIView
from rest_framework import status
from rest_framework.response import Response
from openai import OpenAI
import environ

env = environ.Env()
# reading .env file
environ.Env.read_env()

open_ia_key = env('OPEN_IA_KEY')


class GetOpenIaSharePost(APIView):
    def post(self, request):
        promptType = request.data['promptType']
        companyName = request.data['companyName']
        footprint = request.data['footprint']
        language = request.data['language']

        if not promptType:
            return Response({'message': 'Please proved one prompt'}, status=status.HTTP_400_BAD_REQUEST)

        available_prompts = [
            'business',
            'humanitarian',
            'friendly',
            'awareness',
        ]

        if not 1 <= promptType <= len(available_prompts):
            return Response({'message': 'Invalid prompt number'}, status=status.HTTP_400_BAD_REQUEST)

        selected_prompt = available_prompts[promptType - 1]

        prompt = f'Generate a {selected_prompt} social media post about how {companyName} compensated together with greenpow {footprint} of carbon with max of two sentences in {language}'

        client = OpenAI(
            api_key=open_ia_key,
        )

        chat_completion = client.chat.completions.create(
            messages=[
                {
                    "role": "user",
                    "content": prompt,
                }
            ],
            model="gpt-3.5-turbo",
        )

        return Response({'msg': chat_completion.choices[0].message.content}, status=status.HTTP_200_OK)
