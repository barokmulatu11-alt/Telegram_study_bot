import zipfile
import os
import shutil
from PyPDF2 import PdfReader

def chunk_text(text, chunk_size=5000):
    """Splits a large block of text into chunks safely."""
    chunks = []
    current_idx = 0
    while current_idx < len(text):
        end_idx = current_idx + chunk_size
        if end_idx < len(text):
            last_newline = text.rfind('\n', current_idx, end_idx)
            if last_newline != -1 and last_newline > current_idx + (chunk_size // 2):
                end_idx = last_newline + 1
        
        chunks.append(text[current_idx:end_idx])
        current_idx = end_idx
    return chunks

def extract_and_chunk_pdf(file_path, chunk_size=5000):
    """Reads a single PDF file and chunks the text."""
    reader = PdfReader(file_path)
    text = ""
    for page in reader.pages:
        extracted = page.extract_text()
        if extracted:
            text += extracted + "\n"
            
    return chunk_text(text, chunk_size)

def process_document(file_path, chunk_size=5000):
    """
    Processes either a raw PDF or a ZIP file containing PDFs.
    Returns the text neatly chunked.
    """
    if file_path.lower().endswith('.zip'):
        text = ""
        extract_dir = file_path + "_extracted"
        os.makedirs(extract_dir, exist_ok=True)
        try:
            with zipfile.ZipFile(file_path, 'r') as zip_ref:
                zip_ref.extractall(extract_dir)
            
            # Find and read every PDF contained in the zip
            for root, dirs, files in os.walk(extract_dir):
                for file in files:
                    if file.lower().endswith('.pdf'):
                        pdf_path = os.path.join(root, file)
                        try:
                            reader = PdfReader(pdf_path)
                            for page in reader.pages:
                                extracted = page.extract_text()
                                if extracted:
                                    text += extracted + "\n"
                        except Exception as e:
                            print(f"Failed to read {file} inside ZIP: {e}")
        finally:
            # Cleanup the temporary directory no matter what
            shutil.rmtree(extract_dir, ignore_errors=True)
            
        return chunk_text(text, chunk_size)
    else:
        # Fallback to normal PDF processing
        return extract_and_chunk_pdf(file_path, chunk_size)

async def fetch_and_parse_pdf(chat_id, subject, unit, bot):
    """Dynamically streams file from Telegram's unlimited cloud to memory."""
    import database
    
    file_info = database.get_telegram_file_by_subject(chat_id, subject, unit)
    if file_info and "file_id" in file_info:
        telegram_file_id = file_info["file_id"]
        temp_path = "temp_" + str(chat_id) + "_" + file_info.get("file_name", "dl.pdf")
        
        try:
            tg_file = await bot.get_file(telegram_file_id)
            await tg_file.download_to_drive(temp_path)
            
            chunks = process_document(temp_path)
            os.remove(temp_path)
            return " ".join(chunks)
        except Exception as e:
            print(f"Failed to fetch and parse telegram file: {e}")
            if os.path.exists(temp_path):
                os.remove(temp_path)
                
    # Fallback entirely cleanly to legacy local databases if standard fetch fails or record is local
    return database.get_local_pdf_content(chat_id, subject, unit)
