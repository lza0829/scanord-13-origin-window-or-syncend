`timescale 1ns/1ps
`include "timing_params.vh"

// 坐标原点两听对拍（默认几何：H_SYNC=4 H_BACK=3 H_ACTIVE=16 V_SYNC=2 V_BACK=2 V_ACTIVE=8）。
// 同一行场时序下并跑两个核，仅原点口径相反：
//   核 W：贴窗起算（origin_sync_end=0，policies/coord_origin_porch）。
//   核 S：贴同步尾起算（origin_sync_end=1，policies/coord_origin_sync）。
//
// 测试台以 VSYNC 上升沿为绝对相位锚（该拍即 v=V_SYNC、h=0），自行推算 h/v，
// 逐锚核对：
//   1. 后肩样点（h=H_SYNC、v=V_SYNC，即同步尾沿角）：贴窗核必须非零且等于到窗起点的距离
//      (+H_BACK,+V_BACK)；贴尾核必须为零。两核读数互斥不同。
//   2. 有效窗起点（h=H0、v=V0）：贴窗核必须是 (0,0)；贴尾核必须后移为
//      (+H_BACK,+V_BACK)。
//   3. 窗内读数：贴窗核=(h-H0,v-V0)，贴尾核=(h-HS,v-VS)，两核同沿同拍。
//   4. 同步脉带、前肩及场消隐行（可读区之外）：两核都驱零，驱零区不随口径改变。
module tb_origin_fork;
    localparam integer H_BACK_HERE = `H_BACK_W;
    localparam integer V_BACK_HERE = `V_BACK_W;
    localparam integer H0 = `H_SYNC_W + H_BACK_HERE;
    localparam integer V0 = `V_SYNC_W + V_BACK_HERE;
    localparam integer HE = H0 + `H_ACTIVE_W;
    localparam integer VE = V0 + `V_ACTIVE_W;

    reg clk;
    reg rst_n;
    wire hsync_w, vsync_w, de_w, frame_end_w, mid_fire_w;
    wire hsync_s, vsync_s, de_s, frame_end_s, mid_fire_s;
    wire [`X_W-1:0] xw, xs;
    wire [`Y_W-1:0] yw, ys;
    wire [7:0] fid_w, fid_s;
    wire [3:0] hbo_w, hfo_w, vbo_w, vfo_w;
    wire [3:0] hbo_s, hfo_s, vbo_s, vfo_s;

    scan_core dut_win (
        .clk(clk), .rst_n(rst_n),
        .pol_h_low(1'b1), .pol_v_low(1'b1),
        .mid_arm(1'b0), .mid_line(5'd0),
        .porch_load(1'b0), .origin_sync_end(1'b0),
        .h_back_i(4'd0), .h_front_i(4'd0), .v_back_i(4'd0), .v_front_i(4'd0),
        .hsync(hsync_w), .vsync(vsync_w), .de(de_w),
        .pix_x(xw), .pix_y(yw),
        .frame_end(frame_end_w), .frame_id(fid_w), .mid_fire(mid_fire_w),
        .h_back_o(hbo_w), .h_front_o(hfo_w), .v_back_o(vbo_w), .v_front_o(vfo_w)
    );

    scan_core dut_sync (
        .clk(clk), .rst_n(rst_n),
        .pol_h_low(1'b1), .pol_v_low(1'b1),
        .mid_arm(1'b0), .mid_line(5'd0),
        .porch_load(1'b0), .origin_sync_end(1'b1),
        .h_back_i(4'd0), .h_front_i(4'd0), .v_back_i(4'd0), .v_front_i(4'd0),
        .hsync(hsync_s), .vsync(vsync_s), .de(de_s),
        .pix_x(xs), .pix_y(ys),
        .frame_end(frame_end_s), .frame_id(fid_s), .mid_fire(mid_fire_s),
        .h_back_o(hbo_s), .h_front_o(hfo_s), .v_back_o(vbo_s), .v_front_o(vfo_s)
    );

    integer fail;
    integer beats;
    integer h_est, v_est;
    integer seen_active;
    integer saw_backporch_win, saw_backporch_sync;
    integer saw_window_win, saw_window_sync;
    integer prev_vsync;
    integer origin_seen;

    initial begin
        clk = 0;
        forever #5 clk = ~clk;
    end

    initial begin
        fail = 0;
        beats = 0;
        h_est = 0;
        v_est = 0;
        seen_active = 0;
        saw_backporch_win = 0;
        saw_backporch_sync = 0;
        saw_window_win = 0;
        saw_window_sync = 0;
        prev_vsync = 0;
        origin_seen = 0;
        rst_n = 0;
        repeat (4) @(posedge clk);
        rst_n = 1;
        @(negedge clk);

        // 先等到 VSYNC 上升沿（v=V_SYNC、h=0），据此锁定绝对相位。
        while (!(vsync_w && !prev_vsync)) begin
            prev_vsync = vsync_w;
            @(negedge clk);
        end
        prev_vsync = vsync_w;
        v_est = `V_SYNC_W;
        h_est = 0;

        // 跑满两整帧，第二帧开始核账。
        while (beats < (`V_TOTAL * `H_TOTAL * 2)) begin
            if (beats >= (`V_TOTAL * `H_TOTAL)) begin
                // ---- 第二帧：逐锚核对 ----
                if (de_w) seen_active = seen_active + 1;

                // 两核有效窗必须同沿，原点裁决不得越权改窗。
                if (de_w != de_s) begin
                    $display("ORIGIN_FAIL de_diverged h=%0d v=%0d", h_est, v_est);
                    fail = 1;
                end

                // 1. 后肩样点：横在同步尾沿，纵在场后肩内（此处取窗首行）。
                if ((h_est == `H_SYNC_W) && (v_est == `V_SYNC_W)) begin
                    origin_seen = 1;
                    saw_backporch_win = 1;
                    saw_backporch_sync = 1;
                    if ((xw != H_BACK_HERE) || (yw != V_BACK_HERE)) begin
                        $display("ORIGIN_FAIL win_backporch x=%0d y=%0d expect=%0d,%0d",
                                 xw, yw, H_BACK_HERE, V_BACK_HERE);
                        fail = 1;
                    end
                    if ((xs != 0) || (ys != 0)) begin
                        $display("ORIGIN_FAIL sync_trailing x=%0d y=%0d expect=0,0", xs, ys);
                        fail = 1;
                    end
                    if (((xw == 0) && (yw == 0)) || ((xs != 0) || (ys != 0))) begin
                        $display("ORIGIN_FAIL backporch_not_exclusive win=%0d,%0d sync=%0d,%0d",
                                 xw, yw, xs, ys);
                        fail = 1;
                    end
                end

                // 2. 有效窗起点。
                if ((h_est == H0) && (v_est == V0)) begin
                    saw_window_win = 1;
                    saw_window_sync = 1;
                    if ((xw != 0) || (yw != 0)) begin
                        $display("ORIGIN_FAIL win_window_start x=%0d y=%0d expect=0,0", xw, yw);
                        fail = 1;
                    end
                    if ((xs != H_BACK_HERE) || (ys != V_BACK_HERE)) begin
                        $display("ORIGIN_FAIL sync_window_start x=%0d y=%0d expect=%0d,%0d",
                                 xs, ys, H_BACK_HERE, V_BACK_HERE);
                        fail = 1;
                    end
                end

                // 3. 窗内读数两核逐点相同（口径差恰为一个后肩宽）。
                if ((h_est >= H0) && (h_est < HE) && (v_est >= V0) && (v_est < VE)) begin
                    if (!de_w || !de_s) begin
                        $display("ORIGIN_FAIL window_de_missing h=%0d v=%0d", h_est, v_est);
                        fail = 1;
                    end
                    if ((xw != (h_est - H0)) || (yw != (v_est - V0))) begin
                        $display("ORIGIN_FAIL win_in_window x=%0d y=%0d expect=%0d,%0d",
                                 xw, yw, h_est - H0, v_est - V0);
                        fail = 1;
                    end
                    if ((xs != (h_est - `H_SYNC_W)) || (ys != (v_est - `V_SYNC_W))) begin
                        $display("ORIGIN_FAIL sync_in_window x=%0d y=%0d expect=%0d,%0d",
                                 xs, ys, h_est - `H_SYNC_W, v_est - `V_SYNC_W);
                        fail = 1;
                    end
                end

                // 4. 可读区之外一律归零：两核同口径驱零。
                if ((h_est < `H_SYNC_W) || (h_est >= HE) || (v_est < `V_SYNC_W) || (v_est >= VE)) begin
                    if ((xw != 0) || (yw != 0) || (xs != 0) || (ys != 0)) begin
                        $display("ORIGIN_FAIL blank_nonzero h=%0d v=%0d win=%0d,%0d sync=%0d,%0d",
                                 h_est, v_est, xw, yw, xs, ys);
                        fail = 1;
                    end
                end
            end

            // 相位推进一拍。
            beats = beats + 1;
            h_est = h_est + 1;
            if (h_est == `H_TOTAL) begin
                h_est = 0;
                v_est = (v_est + 1) % `V_TOTAL;
            end
            @(negedge clk);
        end

        if (!saw_backporch_win || !saw_backporch_sync) begin
            $display("ORIGIN_FAIL backporch_anchor_missing");
            fail = 1;
        end
        if (!saw_window_win || !saw_window_sync) begin
            $display("ORIGIN_FAIL window_anchor_missing");
            fail = 1;
        end
        if (!origin_seen) begin
            $display("ORIGIN_FAIL no_origin_sample");
            fail = 1;
        end
        if (seen_active != (`H_ACTIVE_W * `V_ACTIVE_W)) begin
            $display("ORIGIN_FAIL active=%0d expect=%0d", seen_active, `H_ACTIVE_W * `V_ACTIVE_W);
            fail = 1;
        end
        if (fail) begin
            $display("ORIGIN_FAIL");
            $finish;
        end
        $display("ORIGIN_PASS backporch_win=%0d,%0d backporch_sync=0,0 window_start_win=0,0 window_start_sync=%0d,%0d active=%0d",
                 H_BACK_HERE, V_BACK_HERE, H_BACK_HERE, V_BACK_HERE, seen_active);
        $finish;
    end
endmodule
