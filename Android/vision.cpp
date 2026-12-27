// Minimal C ABI over the OpenCV library shipped with MaaFramework.
// Inputs are contiguous NumPy arrays. The callback copies each result before
// the corresponding cv::Mat or vector goes out of scope.
#include <opencv2/imgproc.hpp>
#include <opencv2/imgcodecs.hpp>
#include <cstring>

using Output = void (*)(void*, int, int, int, int);

extern "C" const char* evaluate(const char* op, void* data, int rows, int cols,
                               int channels, void* other, int x, int y, Output output) {
    static thread_local std::string error;
    try {
        auto emit = [&](cv::Mat m) {
            if (!m.isContinuous()) m = m.clone();
            output(m.data, m.rows, m.cols, m.channels(), m.depth());
        };
        const std::string name(op);
        if (name == "phase") {
            cv::Mat a(rows, cols, CV_32F, data), b(rows, cols, CV_32F, other);
            double score;
            auto p = cv::phaseCorrelate(a, b, cv::noArray(), &score);
            emit((cv::Mat_<double>(1, 3) << p.x, p.y, score));
            return nullptr;
        }
        cv::Mat src(rows, cols, CV_8UC(channels), data), dst;
        if (name == "color") cv::cvtColor(src, dst, x);
        else if (name == "resize") cv::resize(src, dst, cv::Size(x, y));
        else if (name == "sobel") cv::Sobel(src, dst, CV_32F, x, y);
        else if (name == "components") {
            cv::Mat stats, centers;
            cv::connectedComponentsWithStats(src, dst, stats, centers);
            emit(dst);
            emit(stats);
            emit(centers);
            return nullptr;
        } else if (name == "encode") {
            std::vector<uchar> buf;
            if (!cv::imencode(".png", src, buf)) return "PNG encoding failed";
            emit(cv::Mat(buf));
            return nullptr;
        } else if (name == "decode") {
            dst = cv::imdecode(src, cv::IMREAD_COLOR);
            if (dst.empty()) return "Image decoding failed";
        } else return "Unknown operation";
        emit(dst);
        return nullptr;
    } catch (const std::exception& e) {
        error = e.what();
        return error.c_str();
    }
}
