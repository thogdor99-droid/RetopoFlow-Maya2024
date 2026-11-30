# RetopoFlow cho Maya 2024


RetopoFlow là panel retopology cho **Autodesk Maya 2024 trên Windows**.

## Mở trong Maya

1. Giải nén ZIP và giữ các tệp Python trong cùng một thư mục.
2. Đóng panel của bộ cài retopology gốc nếu đang mở, rồi mở **Windows → General Editors → Script Editor** trong Maya.
3. Chuyển sang tab **Python** và chạy đoạn sau. Đổi đường dẫn nếu bạn giải nén ở nơi khác.

```python
import sys

folder = r"D:\Blender Addon\RetopoFlow-Maya2024"
if folder not in sys.path:
    sys.path.insert(0, folder)

import retopoflow
retopoflow.show()
```

Mặc định RetopoFlow tìm bộ xử lý trong `%USERPROFILE%\Downloads\zirail 0.97\2022-2024`. Nếu đã chuyển bộ cài, hãy truyền đường dẫn mới khi mở panel. Thư mục đó phải chứa `scripts` và `plug-ins`.

```python
retopoflow.show(backend_root=r"D:\Plugins\RetopoEngine")
```

Bạn có thể lưu đoạn Python vào Shelf để mở panel bằng một nút. Kéo thanh tiêu đề của panel vào cạnh cửa sổ Maya để dock.

## Thao tác

- Chọn mesh nguồn trong Maya, bấm **Use Selected Mesh**, rồi bật **Reference** nếu muốn khóa chọn mesh nguồn. Nếu Maya hỏi về Freeze Transforms, hãy xác nhận khi bạn muốn áp dụng thao tác đó lên mesh.
- Bấm **Start Rail** để vẽ hoặc **Quad Draw** để chuyển chế độ. Tab **Draw** chứa hình stroke, U/V spans, bridge, đối xứng, projection và pinch.
- Tab **Brushes** chứa Relax, Move, Tweak, Freeze Border, Backfaces và Lazy Brush.
- Tab **Viewport** chứa Retopo Overlay, HUD, chỉnh màu và hộp thoại **RetopoFlow Wireframe Settings**.
- **Hotkeys** mở cấu hình phím tắt. **About** hiển thị thông tin công cụ.

## Hiệu năng

RetopoFlow chỉ dọn các mesh có dấu overlay, cập nhật projection một lần cho mỗi thay đổi slider và mở Wireframe Settings khi người dùng yêu cầu. Trong Maya 2024, trung vị của 20 lượt trên scene thử với 1.200 transform rỗng, 50 mesh và 5 mesh có dấu overlay giảm từ **25,8 ms** xuống **4,3 ms** cho thao tác dọn overlay.

## Phụ thuộc

RetopoFlow dùng lại bộ xử lý ZiRail 0.97 của VERTEXTURE từ bộ cài sẵn có. Hai tệp `.mll` gốc xử lý tạo và chỉnh topology. Tên lệnh, node Maya và tùy chọn của bộ xử lý gốc được giữ để tương thích với scene và cấu hình đã có.
