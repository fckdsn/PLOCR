import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from PIL import Image
import fitz
import io
import os
import threading
from datetime import datetime
import easyocr
import numpy as np
import tempfile
import random
import string

class PolishOCRApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Polski OCR - Tworzenie przeszukiwalnych dokumentów PDF")
        self.root.geometry("700x550")
        self.root.resizable(True, True)
        
        self.pdf_path = None
        self.reader = None
        self.setup_ui()
        
    def setup_ui(self):
        title_label = tk.Label(self.root, text="Tworzenie przeszukiwalnych dokumentów PDF", 
                                font=("Arial", 16, "bold"), fg="#2c3e50")
        title_label.pack(pady=10)
        
        desc_label = tk.Label(self.root, text="Konwertuje obrazy i PDF na dokumenty z możliwością wyszukiwania i kopiowania tekstu\n(jakość oryginału jest zachowana)", 
                              font=("Arial", 9), fg="#7f8c8d", justify="center")
        desc_label.pack(pady=5)
        
        self.select_btn = tk.Button(self.root, text="Wybierz plik (PDF, PNG, JPG)", 
                                    command=self.select_file, bg="#3498db", fg="white",
                                    font=("Arial", 12), padx=20, pady=10)
        self.select_btn.pack(pady=10)
        
        self.file_info = tk.Label(self.root, text="Nie wybrano pliku", fg="gray", font=("Arial", 10))
        self.file_info.pack(pady=5)
        
        self.progress = ttk.Progressbar(self.root, mode='indeterminate', length=500)
        self.progress.pack(pady=10)
        
        log_frame = tk.LabelFrame(self.root, text="Log operacji", font=("Arial", 10, "bold"))
        log_frame.pack(pady=10, padx=20, fill="both", expand=True)
        
        self.log_text = tk.Text(log_frame, height=12, width=85, wrap=tk.WORD)
        self.log_text.pack(pady=5, padx=5, fill="both", expand=True)
        
        scrollbar = tk.Scrollbar(self.log_text)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.log_text.config(yscrollcommand=scrollbar.set)
        scrollbar.config(command=self.log_text.yview)
        
        self.start_btn = tk.Button(self.root, text="Utwórz przeszukiwalny PDF", 
                                   command=self.start_ocr, bg="#2ecc71", fg="white",
                                   font=("Arial", 12), padx=20, pady=10, state=tk.DISABLED)
        self.start_btn.pack(pady=10)
        
        self.status_label = tk.Label(self.root, text="Gotowy do pracy", fg="green", font=("Arial", 10))
        self.status_label.pack(pady=5)
        
    def generate_random_index(self, length=6):
        znaki = string.ascii_uppercase + string.digits
        return ''.join(random.choices(znaki, k=length))
        
    def log_message(self, message):
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.log_text.insert(tk.END, f"[{timestamp}] {message}\n")
        self.log_text.see(tk.END)
        self.root.update()
        
    def select_file(self):
        file_path = filedialog.askopenfilename(
            title="Wybierz plik dokumentu",
            filetypes=[
                ("Wszystkie obsługiwane", "*.pdf *.png *.jpg *.jpeg *.bmp *.tiff"),
                ("Pliki PDF", "*.pdf"),
                ("Obrazy", "*.png *.jpg *.jpeg *.bmp *.tiff"),
                ("Wszystkie pliki", "*.*")
            ]
        )
        
        if file_path:
            self.pdf_path = file_path
            filename = os.path.basename(file_path)
            self.file_info.config(text=f"{filename}", fg="green")
            self.start_btn.config(state=tk.NORMAL)
            self.log_message(f"Wybrano plik: {filename}")
            
    def is_image_file(self, file_path):
        return file_path.lower().endswith(('.png', '.jpg', '.jpeg', '.bmp', '.tiff'))
    
    def create_searchable_pdf(self, original_pdf_path, ocr_results, output_path):
        self.log_message("Tworzenie przeszukiwalnego PDF (zachowanie jakości)...")
        
        doc = fitz.open(original_pdf_path)
        
        for page_data in ocr_results:
            page_num = page_data['page'] - 1
            if page_num >= len(doc):
                continue
                
            page = doc[page_num]
            
            for text_item in page_data['texts']:
                text = text_item['text']
                bbox = text_item['bbox']
                
                if bbox and len(bbox) >= 4:
                    x_coords = [p[0] for p in bbox]
                    y_coords = [p[1] for p in bbox]
                    x = min(x_coords)
                    y = min(y_coords)
                    width = max(x_coords) - x
                    height = max(y_coords) - y
                    
                    rect = fitz.Rect(x, y, x + width, y + height)
                    
                    try:
                        annot = page.add_freetext_annot(
                            rect,
                            text,
                            fontsize=max(8, min(14, height * 0.8)),
                            fontname="helv",
                            text_color=(0, 0, 0, 0)
                        )
                        annot.set_border(width=0)
                        annot.set_opacity(0)
                    except Exception as e:
                        self.log_message(f"  Ostrzeżenie: nie można dodać tekstu '{text[:30]}...'")
                        pass
        
        doc.save(output_path, garbage=4, deflate=True, clean=True)
        doc.close()
        self.log_message(f"Utworzono przeszukiwalny PDF: {output_path}")
        
    def process_image_to_searchable_pdf(self, image_path, output_path):
        self.log_message("Przetwarzanie obrazu...")
        
        img = Image.open(image_path)
        
        if img.mode in ('RGBA', 'LA', 'P'):
            rgb_img = Image.new('RGB', img.size, (255, 255, 255))
            rgb_img.paste(img, mask=img.split()[-1] if img.mode == 'RGBA' else None)
            img = rgb_img
        
        temp_pdf = tempfile.NamedTemporaryFile(suffix='.pdf', delete=False).name
        img.save(temp_pdf, "PDF", resolution=150.0)
        
        img_np = np.array(img)
        result = self.reader.readtext(img_np, paragraph=False)
        
        page_texts = []
        if result:
            for bbox, text, confidence in result:
                page_texts.append({
                    'text': text,
                    'confidence': confidence,
                    'bbox': bbox
                })
            self.log_message(f"Znaleziono {len(result)} fragmentów tekstu")
        else:
            self.log_message("Nie znaleziono tekstu")
        
        ocr_results = [{'page': 1, 'texts': page_texts}]
        
        self.create_searchable_pdf(temp_pdf, ocr_results, output_path)
        
        os.unlink(temp_pdf)
        
    def extract_images_without_quality_loss(self, pdf_path):
        self.log_message("Otwieranie pliku PDF...")
        doc = fitz.open(pdf_path)
        images = []
        
        for page_num in range(len(doc)):
            self.log_message(f"Przetwarzanie strony {page_num + 1}/{len(doc)}...")
            page = doc[page_num]
            
            zoom = 200 / 72
            mat = fitz.Matrix(zoom, zoom)
            pix = page.get_pixmap(matrix=mat)
            img_data = pix.tobytes("png")
            img = Image.open(io.BytesIO(img_data))
            images.append((img, page_num + 1))
            
        doc.close()
        self.log_message(f"Wyodrębniono {len(images)} stron")
        return images
        
    def start_ocr(self):
        if not self.pdf_path:
            messagebox.showerror("Błąd", "Najpierw wybierz plik")
            return
            
        self.start_btn.config(state=tk.DISABLED)
        self.select_btn.config(state=tk.DISABLED)
        self.progress.start()
        self.status_label.config(text="Rozpoznawanie...", fg="orange")
        
        thread = threading.Thread(target=self.run_ocr)
        thread.start()
        
    def run_ocr(self):
        try:
            self.log_message("=" * 60)
            self.log_message("ROZPOCZĘCIE PRZETWARZANIA DOKUMENTU")
            self.log_message("=" * 60)
            
            self.log_message("Ładowanie modelu EasyOCR (pierwsze uruchomienie może być długie)...")
            if self.reader is None:
                self.reader = easyocr.Reader(['pl', 'en'], gpu=False)
            self.log_message("Model załadowany!")
            
            random_index = self.generate_random_index(6)
            self.log_message(f"Wygenerowany indeks: {random_index}")
            
            output_pdf = f"{random_index}.pdf"
            
            if self.is_image_file(self.pdf_path):
                self.process_image_to_searchable_pdf(self.pdf_path, output_pdf)
            else:
                pages = self.extract_images_without_quality_loss(self.pdf_path)
                
                all_page_results = []
                
                for idx, (img, page_num) in enumerate(pages):
                    self.log_message(f"Rozpoznawanie strony {page_num}/{len(pages)}...")
                    
                    img_np = np.array(img)
                    
                    result = self.reader.readtext(img_np, paragraph=False)
                    
                    page_texts = []
                    if result:
                        for bbox, text, confidence in result:
                            page_texts.append({
                                'text': text,
                                'confidence': confidence,
                                'bbox': bbox
                            })
                        
                        self.log_message(f"  Znaleziono {len(result)} fragmentów tekstu")
                        sample = result[0][1][:80] if result else "Brak tekstu"
                        self.log_message(f"  Przykład: {sample}...")
                    else:
                        self.log_message(f"  Nie znaleziono tekstu")
                    
                    all_page_results.append({
                        'page': page_num,
                        'texts': page_texts
                    })
                
                self.create_searchable_pdf(self.pdf_path, all_page_results, output_pdf)
            
            self.progress.stop()
            self.status_label.config(text="Gotowe!", fg="green")
            self.log_message("=" * 60)
            self.log_message(f"GOTOWE!")
            self.log_message(f"Plik zapisany: {output_pdf}")
            self.log_message(f"Indeks dokumentu: {random_index}")
            self.log_message("=" * 60)
            
            messagebox.showinfo("Sukces", 
                f"Utworzono przeszukiwalny PDF!\n\n"
                f"Plik: {output_pdf}\n"
                f"Indeks: {random_index}\n\n"
                f"Teraz możesz:\n"
                f"Kopiować tekst z dokumentu\n"
                f"Wyszukiwać tekst (Ctrl+F)\n"
                f"Zaznaczać tekst myszą")
            
        except Exception as e:
            self.progress.stop()
            self.status_label.config(text="Błąd!", fg="red")
            self.log_message(f"BŁĄD: {str(e)}")
            import traceback
            traceback.print_exc()
            messagebox.showerror("Błąd", str(e))
            
        finally:
            self.start_btn.config(state=tk.NORMAL)
            self.select_btn.config(state=tk.NORMAL)

if __name__ == "__main__":
    root = tk.Tk()
    app = PolishOCRApp(root)
    root.mainloop()