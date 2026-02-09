import React, { useState } from 'react';
import { Button, Input, Spin, Card, Row, Col, message, Radio, Form, InputNumber } from 'antd';
import axios from 'axios';
import '../../assets/styles/PersonPage.css';

const apiHost = process.env.REACT_APP_API_HOST;
const apiPort = process.env.REACT_APP_API_PORT;

console.log("API HOST:", process.env.REACT_APP_API_HOST);
console.log("API PORT:", process.env.REACT_APP_API_PORT);


const PersonsPage = () => {
    // Chuẩn hoá URL ảnh từ backend
    const normalizeImageUrl = (rawPath) => {
    if (!rawPath) return "";

    let path = String(rawPath).trim();
    console.log("RAW IMG PATH:", path);

    // absolute URL => dùng luôn
    if (/^https?:\/\//i.test(path)) return path;

    // bỏ mọi "/" đầu
    path = path.replace(/^\/+/, "");

    // ✅ xoá mọi prefix "images/" lặp (kể cả khi backend trả "images/images/..." hoặc "/images/images/...")
    // lúc này path đã không còn "/" đầu nên chỉ cần xử lý "images/"
    path = path.replace(/^(images\/)+/i, "");

    // ✅ nếu backend lỡ trả "static/images/..." thì bạn có thể thêm rule nếu cần (tuỳ bạn)
    // path = path.replace(/^static\/images\/+/i, "");

    const finalUrl = `/images/${path}`;
    console.log("=> final URL:", finalUrl);
    return finalUrl;
    };

    const [searchTerm, setSearchTerm] = useState('');
    const [persons, setPersons] = useState([]);
    const [loading, setLoading] = useState(false);
    const [limit, setLimit] = useState(10);
    const [queryTime, setQueryTime] = useState(null);

    const handleSearch = async () => {
    if (!searchTerm.trim()) {
        message.warning("Vui lòng nhập mô tả trước khi tìm kiếm.");
        return;
    }
    
    const start = performance.now();   // ⭐ Bắt đầu đo thời gian

    setLoading(true);
    try {
        const url = `/detect_persons/get/feature/${encodeURIComponent(searchTerm)}?limit=${limit}`;
        console.log("CALL API:", url);

        const response = await axios.get(url);

        const end = performance.now();

        const duration = (end - start).toFixed(1);
        console.log("⏱️ Query time:", duration, "ms");

        setQueryTime(duration); 

        console.log("RAW RESPONSE DATA:", response.data);

        const data = response.data;

        // Nếu backend trả thẳng mảng -> dùng luôn
        // Nếu trả dạng { results: [...] } -> lấy results
        const personsList = Array.isArray(data)
        ? data
        : (data.results || data.items || []);

        console.log("PARSED PERSONS LIST:", personsList);

        setPersons(personsList);

        if (!personsList || personsList.length === 0) {
        message.info("Không tìm thấy người phù hợp với mô tả này.");
        }
    } catch (error) {
        console.error("Lỗi:", error);
        message.error("Không thể lấy dữ liệu người nhận dạng.");
        setPersons([]);
    } finally {
        setLoading(false);
    }
    };


    const updateDoTinCay = async (index, isTrust) => {
        const person = persons[index];
        const newDoTinCay = isTrust
            ? parseFloat((Math.random() * 0.2 + 0.8).toFixed(2))
            : parseFloat((Math.random() * 0.5).toFixed(2));
        try {
            await axios.put(
                `/detect_persons/put/id/${person.IdNhanDangNguoi}`,
                { DoTinCay: newDoTinCay }
            );
            setPersons((prev) => {
                const newPersons = [...prev];
                newPersons[index] = {
                    ...newPersons[index],
                    DoTinCay: newDoTinCay,
                };
                return newPersons;
            });
            message.success('Cập nhật độ tin cậy thành công!');
        } catch (error) {
            message.error('Cập nhật độ tin cậy thất bại!');
        }
    };
    const cleanDisplay = (s) => {
        if (s == null) return "";
        let t = String(s).trim();

        // bỏ bọc "..." nếu có
        if (t.length >= 2 && t.startsWith('"') && t.endsWith('"')) {
            t = t.slice(1, -1).trim();
        }

        // phòng trường hợp có \" trong string
        t = t.replace(/\\"/g, '"');

        return t;
        };

    const renderPersonCards = () => {
        if (persons.length === 0) {
            return (
                <div style={{ textAlign: 'center', marginTop: 50 }}>
                    {searchTerm
                        ? 'Không tìm thấy người phù hợp.'
                        : 'Nhập mô tả để tìm kiếm.'}
                </div>
            );
        }
        return (
            <div className="person-grid">
                {persons.map((item, index) => {
                    const { Tuoi, GioiTinh, DacTrung, ThoiGian, ViTri, DoTinCay, anh } = item;
                    const camera = anh?.camera;
                    return (
                        <div
                            className="person-card-wrapper"
                            key={item.IdNhanDangNguoi || index}
                        >
                            <Card
                                hoverable
                                cover={
                                    anh?.DuongDan ? (
                                        <div
                                            style={{
                                                height: 200,
                                                display: 'flex',
                                                alignItems: 'center',
                                                justifyContent: 'center',
                                                overflow: 'hidden',
                                                background: '#f5f5f5',
                                            }}
                                        >
                                            <img
                                                alt="Ảnh nhận dạng"
                                                src={normalizeImageUrl(anh?.DuongDan)}
                                                onError={e => {
                                                    e.target.onerror = null;
                                                    e.target.src = '/fallback-image.jpg';
                                                }}
                                                style={{
                                                    maxWidth: '100%',
                                                    maxHeight: '100%',
                                                    objectFit: 'contain',
                                                    transform: 'scale(1)',
                                                }}
                                            />
                                        </div>
                                    ) : (
                                        <div
                                            style={{
                                                height: 200,
                                                background: '#eee',
                                                display: 'flex',
                                                alignItems: 'center',
                                                justifyContent: 'center',
                                            }}
                                        >
                                            Không có ảnh
                                        </div>
                                    )
                                }
                            >
                                <div className="match-actions">
                                    <Radio.Group
                                        optionType="button"
                                        buttonStyle="solid"
                                        size="middle"
                                        onChange={e =>
                                            updateDoTinCay(index, e.target.value === 'trust')
                                        }
                                        value={
                                            item.DoTinCay >= 0.8
                                                ? 'trust'
                                                : item.DoTinCay <= 0.5
                                                ? 'not_trust'
                                                : null
                                        }
                                    >
                                        <Radio.Button value="trust">Phù hợp</Radio.Button>
                                        <Radio.Button value="not_trust">Không phù hợp</Radio.Button>
                                    </Radio.Group>
                                </div>

                                {/* ===========================
                                    TEMP: Ẩn thông tin chi tiết
                                    (thời gian/vị trí/thời gian ảnh/ip camera)
                                    =========================== */}
                                {/*
                                <p>
                                    <b>Thời gian nhận dạng:</b>{' '}
                                    {ThoiGian
                                        ? new Date(ThoiGian).toLocaleString('vi-VN')
                                        : 'Không rõ'}
                                </p>
                                <p>
                                    <b>Vị trí nhận dạng:</b> {cleanDisplay(ViTri) || 'Không rõ'}
                                </p>
                                <p>
                                    <b>Thời gian ảnh:</b>{' '}
                                    {anh?.ThoiGian
                                        ? new Date(anh.ThoiGian).toLocaleString('vi-VN')
                                        : 'Không có'}
                                </p>
                                <p>
                                    <b>IP Camera:</b> {camera?.IpCamera || 'Không rõ'}
                                </p>
                                */}
                            </Card>
                        </div>
                    );
                })}
            </div>
        );
    };

    return (
        <div className="person-search-container">
            <h1>Tìm kiếm người nhận dạng</h1>
            <div className="search-bar" style={{ marginBottom: 24, display: 'flex', alignItems: 'center', gap: '8px' }}>
                <Input
                    style={{ width: 300 }}
                    placeholder="Nhập mô tả để tìm kiếm..."
                    value={searchTerm}
                    onChange={e => setSearchTerm(e.target.value)}
                    onPressEnter={handleSearch}
                />
                <Form.Item label="Số kết quả" style={{ marginBottom: 0 }}>
                    <InputNumber
                        min={1}
                        max={50}
                        value={limit}
                        onChange={(value) => setLimit(value || 1)}
                    />
                </Form.Item>
                <Button type="primary" onClick={handleSearch} loading={loading}>
                    Tìm kiếm
                </Button>
            </div>
            {queryTime && (
                <div
                    style={{
                        marginBottom: 16,
                        fontStyle: "italic",
                        color: "#555",
                    }}
                >
                    ⏱️ Thời gian hệ thống xử lý truy vấn: <b>{queryTime} ms</b>
                </div>
            )}
            <Spin spinning={loading}>
                {renderPersonCards()}
            </Spin>
        </div>
    );
};

export default PersonsPage;
