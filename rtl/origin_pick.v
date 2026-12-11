`include "timing_params.vh"

// Coordinate origin authority: 贴窗起算（mode_window=1）/ 贴同步尾起算（mode_window=0）。
//
// 两听共用同一块「可读区」：有效窗 W 与后肩角域 R 的并集。
//   W = [H_SYNC+H_BACK, +H_ACTIVE) × [V_SYNC+V_BACK, +V_ACTIVE)
//   R = [H_SYNC, H_SYNC+H_BACK)      × [V_SYNC, V_SYNC+V_BACK)
// 可读区之外（同步脉带、前肩、其余行列）横纵一齐驱零；驱零区不随口径改变，
// 绝不半套按窗口起点、半套按同步尾沿。
//
// 贴窗起算（policies/coord_origin_porch）：
//   有效窗第一拍为 (0,0)；同步脉冲尾沿那一拍（后肩角域）读到的是到窗起点的
//   距离，必为非零的 (h_back, v_back)。
// 贴同步尾起算（policies/coord_origin_sync）：
//   同步脉冲尾沿那一拍为 (0,0)；有效窗起点那一拍随之后移，读数为非零的
//   (h_back, v_back)；后肩角域整段都按同步尾沿起算。
//
// 全分支赋值的组合选择：综合只会得到多路器，不会推断锁存器。
module origin_pick (
    input  wire [`X_W:0]   h_count,
    input  wire [`Y_W:0]   v_count,
    input  wire [`X_W-1:0] pix_x_raw,
    input  wire [`Y_W-1:0] pix_y_raw,
    input  wire            in_active,
    input  wire            mode_window,
    output reg  [`X_W-1:0] pix_x,
    output reg  [`Y_W-1:0] pix_y
);
    localparam integer HS = `H_SYNC_W;                 // 同步尾沿（横）
    localparam integer VS = `V_SYNC_W;                 // 同步尾沿（纵）
    localparam integer H0 = `H_SYNC_W + `H_BACK_W;     // 有效窗起点（横）
    localparam integer V0 = `V_SYNC_W + `V_BACK_W;     // 有效窗起点（纵）

    // 后肩角域：同步尾沿之后、有效窗起点之前（横纵同时落入）。
    wire in_back_corner = (h_count >= HS) && (h_count < H0)
                       && (v_count >= VS) && (v_count < V0);

    always @(*) begin
        // 先全量归零，保证任何分支都不留未赋值路径。
        pix_x = {`X_W{1'b0}};
        pix_y = {`Y_W{1'b0}};
        if (in_active) begin
            if (mode_window) begin
                // 贴窗：窗内零基刻度（raw 即以窗起点为零）。
                pix_x = pix_x_raw;
                pix_y = pix_y_raw;
            end else begin
                // 贴同步尾：窗内读数从尾沿量起，窗起点随之后移。
                pix_x = h_count - HS;
                pix_y = v_count - VS;
            end
        end else if (in_back_corner) begin
            if (mode_window) begin
                // 贴窗：后肩样点读到窗起点的距离，必为非零。
                pix_x = H0 - h_count;
                pix_y = V0 - v_count;
            end else begin
                // 贴同步尾：尾沿那一拍为 (0,0)。
                pix_x = h_count - HS;
                pix_y = v_count - VS;
            end
        end
        // 可读区之外保持归零：驱零区与所选原点口径无关。
    end
endmodule
