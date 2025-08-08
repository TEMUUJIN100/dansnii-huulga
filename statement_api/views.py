import pdfplumber
import re
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status
from rest_framework import serializers

class UploadFileSerializer(serializers.Serializer):
    file = serializers.ListField(
        child=serializers.FileField(),
        allow_empty=False
    )

def merge_transaction_lines(lines):
    tx_pattern = re.compile(r"^\d+\s+\d{4}/\d{2}/\d{2}\s+\d{2}:\d{2}")
    merged_lines = []
    buffer = ""

    for line in lines:
        if tx_pattern.match(line):
            if buffer:
                merged_lines.append(buffer.strip())
            buffer = line
        else:
            buffer += " " + line.strip()
    if buffer:
        merged_lines.append(buffer.strip())
    return merged_lines

def normalize_debit_credit_with_sum(line):
    tokens = re.split(r'\s+', line.strip())
    if len(tokens) < 7:
        return None, 0.0, 0.0

    txn_no = tokens[0]
    date = tokens[1]
    time = tokens[2]
    branch = tokens[3]
    init_bal = tokens[4]

    amount_str = tokens[5]
    final_bal = tokens[6]

    desc = " ".join(tokens[7:]) if len(tokens) > 7 else ""

    try:
        amount_val = float(amount_str.replace(',', ''))
    except Exception:
        return None, 0.0, 0.0

    if amount_val < 0:
        debit_val = abs(amount_val)
        credit_val = 0.0
    else:
        debit_val = 0.0
        credit_val = amount_val

    def fmt_val(v):
        return f"{v:,.2f}" if v != 0 else "0"

    debit_str = fmt_val(debit_val)
    credit_str = fmt_val(credit_val)

    normalized_obj = {
        "txn_no": txn_no,
        "date": date,
        "time": time,
        "branch": branch,
        "initial_balance": init_bal,
        "debit": debit_str,
        "credit": credit_str,
        "final_balance": final_bal,
        "description": desc
    }

    return normalized_obj, debit_val, credit_val

@api_view(['POST'])
def upload_pdf(request):
    serializer = UploadFileSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    files = serializer.validated_data['file']
    all_lines_raw = []

    for pdf_file in files:
        with pdfplumber.open(pdf_file) as pdf:
            for page in pdf.pages:
                text = page.extract_text()
                if text:
                    lines = text.split('\n')
                    all_lines_raw.extend(lines)

    merged_lines = merge_transaction_lines(all_lines_raw)

    normalized_lines = []
    total_debit = 0.0
    total_credit = 0.0
    transaction_count = 0
    debit_below_1000_sum = 0.0
    credit_below_1000_sum = 0.0

    for line in merged_lines:
        if re.match(r"^\d+\s+\d{4}/\d{2}/\d{2}\s+\d{2}:\d{2}", line):
            norm_obj, debit_val, credit_val = normalize_debit_credit_with_sum(line)
            if norm_obj:
                normalized_lines.append(norm_obj)
                total_debit += debit_val
                total_credit += credit_val
                transaction_count += 1

                if debit_val < 1000 and debit_val != 0:
                    debit_below_1000_sum += debit_val
                if credit_val < 1000 and credit_val != 0:
                    credit_below_1000_sum += credit_val
            else:
                # fallback in case parsing failed
                normalized_lines.append({"raw_line": line})
        else:
            # Non-transaction lines kept as raw string for now
            normalized_lines.append({"info_line": line})

    return Response({
        "normalized_lines": normalized_lines,
        "total_debit": f"{total_debit:,.2f}",
        "total_credit": f"{total_credit:,.2f}",
        "transaction_count": transaction_count,
        "debit_below_1000_sum": f"{debit_below_1000_sum:,.2f}",
        "credit_below_1000_sum": f"{credit_below_1000_sum:,.2f}"
    }, status=status.HTTP_200_OK)
