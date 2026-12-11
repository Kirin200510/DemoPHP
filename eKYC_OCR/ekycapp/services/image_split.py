import cv2
import numpy as np
from PIL import Image, ImageOps
from io import BytesIO
from werkzeug.datastructures import FileStorage
from flask import current_app as app



class ImageSplitError(Exception):
    pass

class ImageSplitter:
    def __init__(self):
        self.max_side = app.config['MAX_SIDE']
        self.gap_ratio = app.config['GAP_RATIO']
        self.low_ratio = app.config['LOW_RATIO']

    def preprocess(self, image: Image.Image)-> np.ndarray:
        resized=image.copy()
        resized.thumbnail((self.max_side, self.max_side), Image.Resampling.LANCZOS)
        # chuyển đổi ảnh sang ảnh xám 
        gray=cv2.cvtColor(np.array(resized.convert('RGB')), cv2.COLOR_RGB2GRAY)
        
        # Tìm khoảng trống lệch độ sáng lớn nhất của các điểm ảnh để từ đó làm ngưỡng để chia nhóm trắng đen
        _,mask=cv2.threshold(gray,0,255,cv2.THRESH_BINARY_INV+cv2.THRESH_OTSU)

        return mask
    
    def calculate_projection(self,mask: np.ndarray):
        # foreground vùng trắng(nội dung) có giá trị 255, background vùng đen có giá trị 0
        foreground = mask > 0

        horizontal = np.mean(foreground, axis=1) # Giá trị trung bình theo chiều ngang
        vertical = np.mean(foreground, axis=0) # Giá trị trung bình theo chiều dọc
        #xác định mật độ vùng foreground theo chiều ngang và dọc, từ đó xác định các khoảng trống để chia ảnh thành các phần riêng biệt.
        return horizontal, vertical
    
    #Tìm khoảng trống theo dọc hoặc ngang dưới ngưỡng tương đối và xác định vị trí cắt ảnh dựa trên khoảng trống lớn nhất
    def find_gap(self,profile:np.ndarray):
        length=len(profile)
        max_value = np.max(profile)
        if max_value == 0:
            return None
        # ngưỡng tương đối 
        threshold = max_value * self.low_ratio

        # ngưỡng GAP tối thiểu có thể  cắt với từng kích thước hình
        min_gap=max(1,int(np.ceil(length*self.gap_ratio)))

        #các vùng giá trị dưới ngưỡng tương đối
        low_density=profile <= threshold
        

        gaps=[]
        start=None
        for i, low_density in enumerate(low_density):
            if low_density:
                if start is None:
                    start=i
            elif start is not None:
                end=i
                gap_width=end-start
                
                if start>0 and gap_width>=min_gap:
                    gaps.append((start,end))
                start=None

        if not gaps:
            return None
        best_gap=max(gaps,key=lambda x:x[1]-x[0])
        split_position=(best_gap[0]+best_gap[1])//2

        #xđ tỉ lệ khoảng trống theo chiều dài ảnh (để lựa chọn hướng cắt)
        gap_percent=(best_gap[1]-best_gap[0])/length
        return split_position,gap_percent

    def find_split_position(self, mask: np.ndarray):
        horizontal, vertical = self.calculate_projection(mask)
        horizontal_gap = self.find_gap(horizontal)
        vertical_gap = self.find_gap(vertical)

        if horizontal_gap is None and vertical_gap is None:
            raise ImageSplitError("Không tìm thấy khoảng trống để chia ảnh")
        elif horizontal_gap is None:
            return 'vertical', vertical_gap[0]
        elif vertical_gap is None:
            return 'horizontal', horizontal_gap[0]
        elif horizontal_gap[1] > vertical_gap[1]:
            return 'horizontal', horizontal_gap[0]
        elif vertical_gap[1] > horizontal_gap[1]:
            return 'vertical', vertical_gap[0]
        elif horizontal_gap[1] == vertical_gap[1]:
            return 'horizontal', horizontal_gap[0]
        else:
            raise ImageSplitError("Không xác định được hướng chia ảnh")
    
    # quy vị trí cắt theo ảnh gốc
    def map_split_position(self, image: Image.Image, binary: np.ndarray, direction: str, split_position):
        original_width, original_height = image.size
        resized_height, resized_width = binary.shape

        if direction == 'horizontal':
            ratio=original_height / resized_height
        elif direction == 'vertical':
            ratio=original_width / resized_width
        else:
            raise ImageSplitError("Hướng chia ảnh không hợp lệ.")
        return round(split_position * ratio)

    def crop_image(self, image: Image.Image, direction: str, split_position: int)-> tuple[Image.Image, Image.Image]:
        width, height = image.size
        if direction == 'horizontal':
            if split_position <= 0 or split_position >= height:
                raise ImageSplitError("Vị trí cắt không hợp lệ.")
            image1 = image.crop((0, 0, width, split_position))
            image2 = image.crop((0, split_position, width, height))
        elif direction == 'vertical':
            if split_position <= 0 or split_position >= width:
                raise ImageSplitError("Vị trí cắt không hợp lệ.")
            image1 = image.crop((0, 0, split_position, height))
            image2 = image.crop((split_position, 0, width, height))
        else:
            raise ImageSplitError("Hướng chia ảnh không hợp lệ.")

        return image1, image2
    
    def split_document_image(self, image: Image.Image) -> tuple[Image.Image, Image.Image]:
        image=ImageOps.exif_transpose(image)
        mask = self.preprocess(image)
        direction, split_position = self.find_split_position(mask)
        mapped_split_position = self.map_split_position(image, mask, direction, split_position)
        return self.crop_image(image, direction, mapped_split_position)
    
    def convert_image_to_file_storage(self, image: Image.Image, filename: str) -> FileStorage:
        buffer = BytesIO()
        if image.mode not in ['RGB', 'RGBA', 'L']:
            image = image.convert('RGB')
        image.save(buffer, format='PNG')
        buffer.seek(0)
        return FileStorage(stream=buffer, filename=filename, content_type='image/png')
    
    def split_uploaded_image(self, uploaded_image: FileStorage) -> tuple[FileStorage, FileStorage]:
        try:
            with Image.open(uploaded_image) as image:
                image1, image2 = self.split_document_image(image)
        
            file1 = self.convert_image_to_file_storage(image1, f"{uploaded_image.filename}_part1.png")
            file2 = self.convert_image_to_file_storage(image2, f"{uploaded_image.filename}_part2.png")
        except ImageSplitError:
            raise 
        except Exception as e:
            raise ImageSplitError("Lỗi khi chia ảnh")
        return file1, file2

       


        
    