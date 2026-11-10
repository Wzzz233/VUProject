`timescale 1ns / 1ps
//////////////////////////////////////////////////////////////////////////////////
// Company: 
// Engineer: 
// 
// Create Date: 2018/10/13 19:41:28
// Design Name: 
// Module Name: key_test
// Project Name: 
// Target Devices: 
// Tool Versions: 
// Description: 
// 
// Dependencies: 
// 
// Revision:
// Revision 0.01 - File Created
// Additional Comments:
// 
//////////////////////////////////////////////////////////////////////////////////


module key_test( key, SMA);


input  key;       
output [1:0] SMA;  //

wire  key;
reg [1:0]  SMA ;

always @ ( key )
begin

case( key )           //
1'b1:SMA<=2'b11;   //
1'b0:SMA<=2'b00;   //

endcase
end
endmodule

