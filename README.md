# CAD Kho Lạnh

Vẽ kho lạnh, chia tấm panel và xuất PDF, DXF, Excel trên máy tính.

## Mở phần mềm

**[Tải bản Windows 64-bit](https://github.com/Anhvu1107/banvekho/releases/latest)**. Trong mục **Assets**, tải tệp có đuôi **Win64.zip**, giải nén rồi nhấp đúp **CADKhoLanh.exe**. Chạy được ngoại tuyến, không cần cài Python. Bản vẽ tự mở trong trình duyệt mặc định. Có thể thu nhỏ cửa sổ **CAD Kho Lạnh**, bấm **Mở bản vẽ** để mở lại trang và bấm **Thoát ứng dụng** khi dùng xong.

**Bản mã nguồn** dùng **run_app.bat**. Giữ cửa sổ lệnh mở trong lúc vẽ. Trình duyệt tự mở khi phần mềm sẵn sàng. Nếu đang có phiên cũ, hãy dùng trang vừa mở. Nếu đóng nhầm trang, nhấp đúp lại **run_app.bat**.

## Vẽ và xuất hồ sơ

1. Chọn một **Mẫu nhanh** hoặc nhập **Rộng, Dài, Cao** theo mm. Kích thước nhận tối đa một chữ số thập phân. Nhập **2500** cho 2,5 m.
2. Chọn độ dày và khổ chuẩn. Với kho chữ nhật, chọn hướng vách suốt hoặc giữ **Tự động**. Mí 0 là ghép phẳng. Khi đổi độ dày, kiểm tra lại giá trị mí gợi ý.
3. Kiểm tra **Mặt bằng**, **Nóc / đáy**, **3D** và **Bảng cắt panel**. Lăn chuột để phóng to, kéo nền để di chuyển, nhấp đúp để vừa khung. Nếu có lỗi, sửa theo hướng dẫn trên màn hình. Có thể chọn lại mẫu nhanh để khôi phục kích thước và khổ chuẩn.
4. Điền **Thông tin công trình**. Bấm **Xuất PDF** để in cả ba hình trên một trang A4 ngang, **Xuất DXF** để lấy bản vẽ đơn vị mm hoặc **Excel** để tải dự toán và danh sách từng phôi. Trình duyệt quản lý thư mục tải xuống.

Mỗi lần sửa, bản vẽ tự cập nhật. Trình duyệt nhớ cấu hình hợp lệ gần nhất theo địa chỉ đang mở. Chọn mẫu khác sẽ thay kích thước và quy cách panel. Hãy xuất hồ sơ cần giữ trước khi đổi mẫu.

### In cả bản vẽ trên một trang

Nút **Xuất PDF** trên thanh đầu trang dùng kích thước và thông tin công trình đang nhập. Bên trái là mặt bằng và bố trí nóc đáy. Bên phải là hình chiếu cạnh, ghi chú, khung tên và hai ô ký xác nhận. Mức thu phóng và tùy chọn ẩn kích thước trên màn hình không ảnh hưởng bản in. Chọn giấy **A4 ngang** và **Kích thước thực** khi in. Đọc số đo ghi trên hình theo mm.

Kho chữ nhật dùng mặt cắt dọc và góc chiếu 30°. Kho đa giác dùng sơ đồ tấm nóc và đáy riêng theo đường biên, kèm góc nhìn bên ngoài. Để tải riêng mặt cắt kho chữ nhật và bảng cắt, chọn **Nóc / đáy → PDF nóc đáy**.

### Hai vách dài cùng chiều

Chọn **Cùng chiều** để đặt tấm 560 mm ở đầu phải của cả hai vách dài trên mẫu PS 75. Với kích thước khác, bật tùy chọn này ở mục **Tùy chỉnh vật tư**. Nhập tên đơn vị, khách hàng và ghi chú trong **Thông tin công trình** nếu cần in lên bản vẽ.

Trong mặt bằng chữ nhật, dấu ngàm chỉ đặt tại mối ghép giữa tấm. Đọc vách sau và trước từ trái qua phải, hai vách bên từ trên xuống. Dấu trừ ở hai vách bên xoay theo chiều vách.

### Hình chiếu cạnh

Với kho chữ nhật, chọn **3D → Hình chiếu cạnh** để xem mặt cắt trước, nóc và vách phải. Đọc các tấm nóc và đáy từ trái sang phải, vách phải từ trước ra sau. Bỏ chọn **Kích thước** để nhìn rõ mí ghép và dấu ngàm. Chọn **Bên ngoài** để xem kho với đủ vách. Kho đa giác dùng góc nhìn bên ngoài.

### Bố trí nóc đáy

Vào **Nóc / đáy → Mặt cắt** để xem cả nóc và đáy kho chữ nhật theo chiều dài. Chọn **Sơ đồ tấm** để tra mã từng tấm trên bảng cắt. Nút **PDF nóc đáy** tải bản in A4 ngang. Bản DXF cũng có mặt cắt ngay dưới mặt bằng.

- Hai hàng đọc cùng chiều từ trái sang phải. Với mẫu tiêu chuẩn, mỗi hàng gồm mí 30 mm, tấm 500 mm, hai tấm 1220 mm và mí 30 mm. Các tấm dài 2500 mm. Hai đường ghép cách mép trái lần lượt 530 mm và 1750 mm.
- Tại mỗi mối ghép, nóc có dấu + bên trái và − bên phải. Đáy có dấu − bên trái và + bên phải. Bảng Excel ghi dấu tại cạnh tương ứng của từng tấm.
- Mí 0 chuyển sang ghép phẳng. Kho đa giác hiển thị sơ đồ cắt theo đường bao, không áp dụng mặt cắt chữ nhật.

### Kho chữ L và đa giác

Chọn mẫu có sẵn hoặc vào **Đa giác → Vẽ mới**. Bấm lần lượt các góc, rồi bấm điểm đầu, nhấp đúp điểm cuối hoặc bấm **Khép hình**. Kéo chấm để chỉnh theo lưới 50 mm hoặc sửa chiều dài cạnh. **Nắn 90°** dùng cho hình có các cạnh gần ngang, dọc xen kẽ. **Hoàn tác** lùi một bước chỉnh hình.

## Cách đọc kết quả

- Trục X là chiều dài, trục Y là chiều rộng. Ô lọt lòng hiển thị theo thứ tự dài × rộng × cao. Với đa giác, đó là kích thước khung bao trong.
- Mí góc là phần gia công ở đầu vách. Kho tiêu chuẩn 2500 × 3000 × 2200 mm, dày 75 mm, khổ 1220 mm và mí 30 mm có 16 tấm. Giá panel tính theo 39,20 m² phủ bì. Tổng diện tích phôi là 38,64 m².
- Mặc định phần mềm tính V ở trần, chân và các góc đứng, làm tròn lên theo mét cho từng loại. Mẫu tiêu chuẩn cần 31 m V trong và 31 m V ngoài. Nếu dùng U ở chân kho, bật **Tùy chỉnh vật tư → Dùng U thay V ở chân kho** để tính 11 m U và 20 m V mỗi loại.
- **Excel** để trống đơn giá. Nhập giá thực tế vào các ô vàng **E8 đến E14** trên trang **Dự toán** để tính thành tiền. Bổ sung cửa, keo, vật tư phụ, vận chuyển, hao hụt và thuế theo công trình.
- Vách tính theo chiều cao phủ bì, chưa trừ ô cửa. Kích thước nóc và đáy đa giác là phôi bao trước khi cắt theo đường biên DXF. Tấm dài trên 6 m sẽ có cảnh báo và chưa tự chia mối nối. Đối chiếu ngàm, góc cắt, mối nối và phương án treo trần với xưởng trước khi sản xuất.

## Cài đặt và kiểm tra

Bản Windows chỉ lắng nghe trên 127.0.0.1, tự chọn cổng từ 8765. Bản mã nguồn dùng cổng từ 8000. Mỗi địa chỉ lưu bộ thông số gần nhất riêng trong trình duyệt. Tệp ZIP không chứa hồ sơ đã lưu của bạn. Hãy chép riêng những bản vẽ và bảng tính đã xuất nếu cần chuyển máy.

Để chạy mã nguồn trên máy khác, chép mã nguồn kèm **core/template.xlsx** và **requirements.txt**, bỏ thư mục **.venv**. Cài uv hoặc Python 3.11 và nhấp đúp **run_app.bat** khi có mạng để tạo môi trường mới.

Để kiểm tra trên Windows, mở PowerShell trong thư mục dự án và chạy `.\run_app.bat --check`. Các bài kiểm thử nằm trong thư mục **tests**.

## Đóng gói lại sau khi sửa mã nguồn

Trên Windows x64 có uv, mở PowerShell tại thư mục dự án rồi chạy

```powershell
uv run --no-project --python 3.11 --with-requirements requirements.txt --with pyinstaller==6.22.3 python build_windows.py
```

Lệnh tạo bản chạy độc lập, kiểm tra chia tấm cùng các chức năng xuất tệp rồi ghi tệp EXE và ZIP vào **output/windows**. Đóng bản EXE đang chạy từ thư mục này trước khi ghi đè.
