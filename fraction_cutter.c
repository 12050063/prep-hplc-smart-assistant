/*
 * 反相制备液相色谱（Waters 2489 / Gilson）核心切管引擎 —— 纯 C 语言教学版
 *
 * 特点：
 *   1. 只依赖标准库 stdio.h 和 math.h，可在 Dev-C++ / Code::Blocks / GCC / 在线 C 编译器直接运行；
 *   2. 完整实现 4 个核心步骤：
 *        ① 滑动平均去噪（moving_average）
 *        ② 简单线性基线扣除（subtract_baseline）
 *        ③ 状态机自动切管：跳过 FC Start 前的溶剂峰 + 谷底切开 + 单管满 48 秒换管
 *        ④ 16.3 秒管路收集延迟补偿
 *   3. 全部数据为程序内部生成的仿真曲线，不含任何公司涉密数据。
 *
 * 编译运行（装了 GCC 时）：
 *   gcc fraction_cutter.c -o fraction_cutter -lm
 *   ./fraction_cutter
 */

#include <stdio.h>
#include <math.h>

#define N 600           /* 采样点总数：15 分钟共 600 个点，每点间隔 0.025 min (1.5 秒) */
#define MAX_TUBES 30    /* 最多记录 30 管 */

/* 用结构体存“每一管”的信息：UV 检测时间窗 + 实际阀门开/关时间窗 */
typedef struct {
    int id;             /* 管号：1, 2, 3... */
    double uv_start;    /* UV 检测池看到峰开始的时间 (min) */
    double uv_end;      /* UV 检测池看到峰结束的时间 (min) */
    double valve_open;  /* 收集器阀门实际打开时间 (min) */
    double valve_close; /* 收集器阀门实际关闭时间 (min) */
} Tube;

/* ① 滑动平均去噪：用前后共 5 个点的平均值抹平基线小毛刺 */
void moving_average(const double y_in[], double y_out[], int n, int half_win) {
    for (int i = 0; i < n; i++) {
        double sum = 0.0;
        int count = 0;
        for (int j = i - half_win; j <= i + half_win; j++) {
            if (j >= 0 && j < n) {  /* 防止数组下标越界 */
                sum += y_in[j];
                count++;
            }
        }
        y_out[i] = sum / count;
    }
}

/* ② 简单线性基线扣除：用开头和结尾各 5% 平坦区连一条直线当作漂移基线 */
void subtract_baseline(const double t[], const double y_in[], double y_out[], int n) {
    int k = (int)(n * 0.05);
    if (k < 5) k = 5;

    double sum_y_left = 0.0, sum_t_left = 0.0;
    double sum_y_right = 0.0, sum_t_right = 0.0;

    for (int i = 0; i < k; i++) {
        sum_y_left += y_in[i];
        sum_t_left += t[i];
        sum_y_right += y_in[n - 1 - i];
        sum_t_right += t[n - 1 - i];
    }

    double y_left  = sum_y_left / k;
    double t_left  = sum_t_left / k;
    double y_right = sum_y_right / k;
    double t_right = sum_t_right / k;

    /* 斜率 = (右端高度 - 左端高度) / (右端时间 - 左端时间) */
    double slope = (y_right - y_left) / (t_right - t_left);

    for (int i = 0; i < n; i++) {
        double base = y_left + slope * (t[i] - t_left);
        double val = y_in[i] - base;
        y_out[i] = (val > 0.0) ? val : 0.0; /* 小于 0 的部分截断为 0 */
    }
}

/* 辅助函数：把一管记录存进 tubes 数组里 */
void save_tube(Tube tubes[], int *count, double u_start, double u_end, double delay_min) {
    if (*count >= MAX_TUBES) return;
    Tube tb;
    tb.id = (*count) + 1;
    tb.uv_start = u_start;
    tb.uv_end = u_end;
    /* 核心：阀门实际开/关时间 = UV 检测到峰的时间 + 管路延迟时间 */
    tb.valve_open  = u_start + delay_min;
    tb.valve_close = u_end   + delay_min;
    tubes[*count] = tb;
    (*count)++;
}

/* ③ 状态机自动切管（本程序最核心的函数！） */
int cut_fractions(
    const double t[],       /* 时间轴 (min) */
    const double y[],       /* 去噪且扣除基线后的 UV 信号 (AU) */
    int n,
    double threshold,       /* 触发阈值 Level，例如 0.12 AU */
    double fc_start,        /* 收集开始时间（屏蔽前面的溶剂峰） */
    double max_tube_sec,    /* 单管最大收集秒数，如 15mL管×80%÷15mL/min = 48 秒 */
    double delay_sec,       /* 分流到收集器的管路延迟（Waters 常见 16.3 秒） */
    Tube tubes[]
) {
    double dt = t[1] - t[0];
    double max_tube_min = max_tube_sec / 60.0;
    double delay_min = delay_sec / 60.0;

    /* 计算相邻点斜率（近似一阶导数），用来判断“谷底” */
    double dy[N];
    dy[0] = 0.0;
    dy[n - 1] = 0.0;
    for (int i = 1; i < n - 1; i++) {
        dy[i] = (y[i + 1] - y[i - 1]) / (2.0 * dt);
    }

    int in_peak = 0;        /* 状态开关：0 = 没在接管，1 = 正在接管 */
    double seg_start = 0.0; /* 当前这整个峰群的起始时间 */
    double tube_start = 0.0;/* 当前这一管液体的起始时间 */
    int tube_count = 0;

    for (int i = 1; i < n - 1; i++) {
        /* 还没到 FC Start：直接跳过（屏蔽前面 2~3 min 的溶剂大峰） */
        if (t[i] < fc_start) {
            if (in_peak == 1) {
                save_tube(tubes, &tube_count, tube_start, t[i], delay_min);
                in_peak = 0;
            }
            continue;
        }

        if (in_peak == 0) {
            /* 状态 0 -> 1：信号刚超过阈值，开始接第一管 */
            if (y[i] >= threshold) {
                in_peak = 1;
                seg_start = t[i];
                tube_start = t[i];
            }
        } else {
            double dur = t[i] - tube_start; /* 这一管已经接了多久 (min) */

            /* 查找过去 18 个点里的最高峰，判断当前点是不是明显的低谷 */
            double local_max = 0.0;
            int back_start = (i - 18 >= 0) ? (i - 18) : 0;
            for (int j = back_start; j <= i; j++) {
                if (y[j] > local_max) local_max = y[j];
            }

            /* 谷底条件：斜率从明显下降(<-0.15)变成不再下降(>=-0.02)，且已接超过 0.18 min */
            int is_valley = (dy[i - 1] < -0.15 && dy[i] >= -0.02 &&
                             dur >= 0.18 && y[i] < 0.75 * local_max);

            if (y[i] < threshold * 0.85) {
                /* 情况 A：信号落回基线 -> 结束当前峰（过短毛刺 <0.08 min 丢弃） */
                if ((t[i] - seg_start) >= 0.08) {
                    save_tube(tubes, &tube_count, tube_start, t[i], delay_min);
                }
                in_peak = 0;
            } else if (is_valley || dur >= max_tube_min) {
                /* 情况 B：碰到双峰谷底 或 这一管快满了(>=48秒) -> 切开并马上换下一管 */
                save_tube(tubes, &tube_count, tube_start, t[i], delay_min);
                tube_start = t[i];
            }
        }
    }

    /* 扫到末尾如果还在接管，把最后一管收尾保存 */
    if (in_peak == 1 && (t[n - 1] - tube_start) >= 0.08) {
        save_tube(tubes, &tube_count, tube_start, t[n - 1], delay_min);
    }

    return tube_count;
}

/* 辅助函数：生成一条高斯峰 y = amp * exp(-0.5 * ((t - center)/sigma)^2) */
double gaussian(double t, double amp, double center, double sigma) {
    double z = (t - center) / sigma;
    return amp * exp(-0.5 * z * z);
}

int main(void) {
    double t[N], y_raw[N], y_smooth[N], y_proc[N];
    Tube tubes[MAX_TUBES];

    /* 构造一条 15 分钟仿真制备曲线：
     *   - 2.45 min: 溶剂峰 (将被 FC Start = 4.0 min 屏蔽)
     *   - 11.85 min: 主峰 (2.35 AU)
     *   - 12.62 min: 相邻杂质肩峰 (0.72 AU)
     *   - 另加一条往下漂移的基线 + 轻微周期噪声（模拟真实仪器基线毛刺）
     */
    for (int i = 0; i < N; i++) {
        t[i] = 15.0 * i / (N - 1);
        double solvent  = gaussian(t[i], 2.20, 2.45, 0.25);
        double main_pk  = gaussian(t[i], 2.35, 11.85, 0.25);
        double imp_pk   = gaussian(t[i], 0.72, 12.62, 0.22);
        double baseline = 0.28 - 0.015 * t[i];
        double noise    = 0.015 * sin(i * 1.7);
        double val      = solvent + main_pk + imp_pk + baseline + noise;
        if (val > 2.50) val = 2.50; /* 模拟 2.5 AU 检测器平顶饱和 */
        if (val < 0.0)  val = 0.0;
        y_raw[i] = val;
    }

    /* 执行完整处理流程：去噪 -> 基线扣除 -> 自动切管（开启 16.3 秒延迟补偿） */
    moving_average(y_raw, y_smooth, N, 2);
    subtract_baseline(t, y_smooth, y_proc, N);

    double delay_sec = 16.3;     /* Waters 分流到收集器管路延迟 */
    double fc_start  = 4.0;      /* 跳过 0~4 min 的溶剂峰 */
    double max_tube_sec = 48.0;  /* 15mL 管 × 80% 满管 ÷ 15 mL/min = 48 秒 */
    double threshold = 0.12;     /* 触发阈值 */

    int n_tubes = cut_fractions(t, y_proc, N, threshold, fc_start, max_tube_sec, delay_sec, tubes);

    printf("=============================================================\n");
    printf(" 反相制备自动切管结果（纯 C 语言版 | 延迟补偿 = %.1f 秒）\n", delay_sec);
    printf(" 屏蔽时间 FC Start = %.1f min | 单管上限 = %.0f 秒 | 共切 %d 管\n",
           fc_start, max_tube_sec, n_tubes);
    printf("-------------------------------------------------------------\n");
    printf(" 管号 |   UV 检测窗 (min)   |  实际阀门开/关 (min, +16.3s)\n");
    printf("-------------------------------------------------------------\n");
    for (int i = 0; i < n_tubes; i++) {
        printf("  #%d  |  %5.2f  -->  %5.2f  |    %5.2f  -->  %5.2f\n",
               tubes[i].id,
               tubes[i].uv_start, tubes[i].uv_end,
               tubes[i].valve_open, tubes[i].valve_close);
    }
    printf("=============================================================\n");

    return 0;
}
