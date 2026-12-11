`timescale 1ns/1ps
`include "timing_params.vh"

module tb_pixel_xy;
    reg clk;
    reg rst_n;
    wire hsync, vsync, de, frame_end, mid_fire;
    wire [`X_W-1:0] pix_x;
    wire [`Y_W-1:0] pix_y;
    wire [7:0] frame_id;
    wire [3:0] h_back_o, h_front_o, v_back_o, v_front_o;

    integer fail, seen_active, max_x, max_y, bad_zero, saw_xy, blank_corner, mixed_axes;

    scan_core dut (
        .clk       (clk),
        .rst_n     (rst_n),
        .pol_h_low (1'b1),
        .pol_v_low (1'b1),
        .mid_arm   (1'b0),
        .mid_line  (5'd0),
        .porch_load(1'b0),
        .origin_sync_end(1'b0),
        .h_back_i  (4'd0),
        .h_front_i (4'd0),
        .v_back_i  (4'd0),
        .v_front_i (4'd0),
        .hsync     (hsync),
        .vsync     (vsync),
        .de        (de),
        .pix_x     (pix_x),
        .pix_y     (pix_y),
        .frame_end (frame_end),
        .frame_id  (frame_id),
        .mid_fire  (mid_fire),
        .h_back_o  (h_back_o),
        .h_front_o (h_front_o),
        .v_back_o  (v_back_o),
        .v_front_o (v_front_o)
    );

    initial begin
        clk = 0;
        forever #5 clk = ~clk;
    end

    initial begin
        fail = 0;
        seen_active = 0;
        max_x = 0;
        max_y = 0;
        bad_zero = 0;
        saw_xy = 0;
        blank_corner = 0;
        mixed_axes = 0;
        rst_n = 0;
        repeat (4) @(posedge clk);
        rst_n = 1;

        repeat (`H_TOTAL * `V_TOTAL + 16) begin
            @(posedge clk);
            if (de) begin
                seen_active = seen_active + 1;
                saw_xy = 1;
                if (pix_x > max_x) max_x = pix_x;
                if (pix_y > max_y) max_y = pix_y;
                if (pix_x >= `H_ACTIVE_W) begin
                    $display("XY_FAIL x_oob x=%0d", pix_x);
                    fail = 1;
                end
                if (pix_y >= `V_ACTIVE_W) begin
                    $display("XY_FAIL y_oob y=%0d", pix_y);
                    fail = 1;
                end
            end else begin
                // 贴窗起算（默认口径）：窗外驱零按同一原点统一贯彻——
                // 后肩角域的样点读「到窗起点的距离」而非零，其余消隐拍横纵一齐归零；
                // 绝不允许一轴为零一轴非零的半套读数。
                if ((pix_x == 0) != (pix_y == 0)) begin
                    $display("XY_FAIL mixed_blank_axes x=%0d y=%0d", pix_x, pix_y);
                    mixed_axes = mixed_axes + 1;
                    fail = 1;
                end
                if ((pix_x != 0) || (pix_y != 0)) begin
                    if ((pix_x > `H_BACK_W) || (pix_y > `V_BACK_W)) begin
                        $display("XY_FAIL blank_out_of_origin x=%0d y=%0d", pix_x, pix_y);
                        fail = 1;
                    end
                    blank_corner = blank_corner + 1;
                end
            end
        end

        if (seen_active != (`H_ACTIVE_W * `V_ACTIVE_W)) begin
            $display("XY_FAIL active_count=%0d expect=%0d", seen_active, `H_ACTIVE_W * `V_ACTIVE_W);
            fail = 1;
        end
        if (!saw_xy || (max_x != (`H_ACTIVE_W - 1))) begin
            $display("XY_FAIL max_x=%0d", max_x);
            fail = 1;
        end
        if (!saw_xy || (max_y != (`V_ACTIVE_W - 1))) begin
            $display("XY_FAIL max_y=%0d", max_y);
            fail = 1;
        end
        // 一帧内后肩角域的样点数恰为 H_BACK_W * V_BACK_W；贴窗口径下它们非零。
        if (blank_corner != (`H_BACK_W * `V_BACK_W)) begin
            $display("XY_FAIL backporch_corner=%0d expect=%0d", blank_corner, `H_BACK_W * `V_BACK_W);
            fail = 1;
        end
        if (mixed_axes != 0) begin
            $display("XY_FAIL mixed_blank_axes_total=%0d", mixed_axes);
            fail = 1;
        end

        if (fail) begin
            $display("XY_FAIL");
            $finish;
        end
        $display("XY_PASS active=%0d max_x=%0d max_y=%0d", seen_active, max_x, max_y);
        $finish;
    end
endmodule
