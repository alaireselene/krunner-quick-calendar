# KRunner Quick Calendar

Tra ngày và phép chia trong một truy vấn, tính khoảng thời gian và đổi lịch âm.

https://github.com/user-attachments/assets/c4deb4dd-3e84-4f02-a3be-def28ea7174b

Runner này cho phép tính nhanh và tra ngày bằng câu tiếng Việt ngắn ngay trong KRunner, trong khi calculator thường vẫn hoạt động. Nó hỗ trợ phần trăm, ngày trong năm, thứ, ngày tương đối, khoảng ngày có giờ, và đổi ngày âm trong phạm vi 1900–2100. [Logic runner](quick-calendar.py) và [khai báo cú pháp](quick-calendar.desktop)

## Điều kiện

Cần Fedora KDE Plasma 6 chạy Wayland và một phiên KDE đang hoạt động. Cài các gói hệ thống một lần bằng quyền quản trị

```bash
sudo dnf install python3-pip python3-dbus python3-gobject-base
```

Sau đó chạy trình cài bằng người dùng desktop, không dùng `sudo`. Phụ thuộc Python được ghim trong [requirements.txt](requirements.txt).

## Cài lại sau khi reset máy

```bash
cd /path/to/krunner-quick-calendar
./install.sh
```

Đăng xuất rồi vào lại phiên KDE nếu KRunner chưa nạp runner mới. Không cần tắt calculator mặc định.

## Kiểm tra nhanh

Mở KRunner và thử từng truy vấn sau

- `20/11` để tra ngày trong năm hiện tại
- `21/11/2026` để tra thứ và ngày âm
- `từ 21/11/2026 08:00 đến 28/11/2026 10:30` để tính khoảng thời gian
- `13/10/2026 âm lịch` để đổi ngày âm sang dương
- `15% của 240` để tính phần trăm

Kết quả phải xuất hiện dưới Quick Calendar và có thể chạy để chép giá trị vào clipboard.

## Gỡ cài đặt và giới hạn nâng cấp

Trong phiên KDE, từ thư mục repo chạy

```bash
./uninstall.sh
```

Runner chỉ được kiểm tra với các gói DBus/GObject của Fedora và bản `lunar-vn` đã ghim. Khi đổi Python, Plasma hoặc cách nạp DBus runner, hãy chạy lại cài đặt rồi kiểm tra các truy vấn trên. Khoảng năm âm lịch ngoài 1900–2100 không thuộc phạm vi hỗ trợ.
