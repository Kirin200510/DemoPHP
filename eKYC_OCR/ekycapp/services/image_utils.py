from PIL import Image, ImageOps
from io import BytesIO
from werkzeug.datastructures import FileStorage

class ImageNormalizeError(Exception):
    pass

class ImageNormalizer:
    def normalize_exif(self, image:FileStorage) -> FileStorage:
        try:
            image.seek(0)
            with Image.open(image) as img:
                orientation = img.getexif().get(274,1)
                if orientation not in [2, 3, 4, 5, 6, 7, 8]:
                    return image
                img_format=img.format
                normalize_image = ImageOps.exif_transpose(img)
                buffer = BytesIO()
                if img_format=='JPEG':
                    normalize_image = normalize_image.convert('RGB')
                    normalize_image.save(buffer, format='JPEG', quality=95)
                else:
                    normalize_image.save(buffer, format='PNG')

                buffer.seek(0)
                return FileStorage(stream=buffer, filename=image.filename, content_type=f'image/{img_format.lower()}')
        except (OSError, ValueError, SyntaxError) as e:
            raise ImageNormalizeError(f"Không thể chuẩn hóa ảnh: {str(e)}")
        finally:
            image.seek(0)