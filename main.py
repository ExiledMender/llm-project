import os
import argparse
from dotenv import load_dotenv
from google import genai
from google.genai import types
from google.genai.errors import ServerError
from prompts import system_prompt
from functions.call_function import available_functions
from functions.get_files_info import schema_get_files_info, get_files_info
from functions.get_file_content import schema_get_file_content
from functions.write_file_content import schema_write_file
from functions.run_python_file import schema_run_python_file
from functions.call_function import call_function
from config import MAX_ITERATIONS

load_dotenv()
api_key = os.environ.get("GEMINI_API_KEY")

if not api_key:
    raise ValueError("GEMINI_API_KEY environment variable not set.")

client = genai.Client(api_key=api_key)

def main():
    parser = argparse.ArgumentParser(description="Generate content using Gemini API")
    parser.add_argument(
        "user_prompt",
        type=str,
        help="The prompt to send to the Gemini model"
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable verbose output"
    )
    
    args = parser.parse_args()

    messages = [
        types.Content(
            role="user",
            parts=[types.Part(text=args.user_prompt)]
        )
    ]

    for _ in range(MAX_ITERATIONS):
        try:
            response = client.models.generate_content(
                model="gemini-2.5-flash",
                contents = messages,
                config=types.GenerateContentConfig(
                    tools=[available_functions],
                    system_instruction=system_prompt,
                    temperature=0
                )
            )
        except ServerError as e:
            print("Error: Model is temporarily unavailable. Please try again later.")
            return

        if response.usage_metadata == None:
            raise Exception("No usage metadata returned from Gemini API request")

        if not response.candidates:
            raise Exception("No candidates returned from Gemini API")

        for candidate in response.candidates:
            messages.append(candidate.content)

        if not response.function_calls:
            print(response.text)
            return

        function_results = []

        for function_call in response.function_calls:
            function_call_result = call_function(function_call, verbose=args.verbose)

            if not function_call_result.parts:
                raise Exception("Function call returned no parts")

            function_response = function_call_result.parts[0].function_response
            if function_response is None or function_response.response is None:
                raise Exception("Invalid function response")

            function_results.append(function_call_result.parts[0])

            if args.verbose:
                print(f"-> {function_response.response}")

        messages.append(
            types.Content(
                role="user",
                parts=function_results
            )
        )


    print("Error: model did not produce a final response after 20 iterations")
if __name__ == "__main__":
    main()
