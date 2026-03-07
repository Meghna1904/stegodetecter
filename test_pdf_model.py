import traceback
from pdf_stego import predict_pdf
from test_flask_api import create_dummy_pdf

try:
    pdf_path = create_dummy_pdf()
    print("Predicting...")
    res = predict_pdf(pdf_path)
    print("Result:", res)
except Exception as e:
    traceback.print_exc()
