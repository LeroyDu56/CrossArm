/PROG  RELDIRECT
/ATTR
OWNER		= MNEDITOR;
COMMENT		= "RelDirect";
PROG_SIZE	= 0;
CREATE		= DATE 26-01-01  TIME 00:00:00;
MODIFIED	= DATE 26-01-01  TIME 00:00:00;
FILE_NAME	= ;
VERSION		= 0;
LINE_COUNT	= 244;
MEMORY_SIZE	= 0;
PROTECT		= READ_WRITE;
TCD:  STACK_SIZE	= 0,
      TASK_PRIORITY	= 50,
      TIME_SLICE	= 0,
      BUSY_LAMP_OFF	= 0,
      ABORT_REQUEST	= 0,
      PAUSE_REQUEST	= 0;
DEFAULT_GROUP	= 1,*,*,*,*;
CONTROL_CODE	= 00000000 00000000;
/MN
   1:  !RAPID RelToolRun.RelDirect ;
   2:  UFRAME_NUM=1 ;
   3:  UTOOL_NUM=1 ;
   4:L P[1] 200mm/sec FINE    ;
   5:  UFRAME_NUM=0 ;
   6:  UTOOL_NUM=9 ;
   7:  PR[R[90]]=LPOS    ;
   8:  R[90]=R[90]+1    ;
   9:  UFRAME_NUM=1 ;
  10:  UTOOL_NUM=1 ;
  11:L P[2] 200mm/sec FINE    ;
  12:  UFRAME_NUM=0 ;
  13:  UTOOL_NUM=9 ;
  14:  PR[R[90]]=LPOS    ;
  15:  R[90]=R[90]+1    ;
  16:  UFRAME_NUM=1 ;
  17:  UTOOL_NUM=1 ;
  18:J P[3] 22% FINE    ;
  19:  UFRAME_NUM=0 ;
  20:  UTOOL_NUM=9 ;
  21:  PR[R[90]]=LPOS    ;
  22:  R[90]=R[90]+1    ;
  23:  UFRAME_NUM=1 ;
  24:  UTOOL_NUM=1 ;
  25:L P[4] 200mm/sec FINE    ;
  26:  UFRAME_NUM=0 ;
  27:  UTOOL_NUM=9 ;
  28:  PR[R[90]]=LPOS    ;
  29:  R[90]=R[90]+1    ;
  30:  UFRAME_NUM=1 ;
  31:  UTOOL_NUM=1 ;
  32:L P[5] 200mm/sec FINE    ;
  33:  UFRAME_NUM=0 ;
  34:  UTOOL_NUM=9 ;
  35:  PR[R[90]]=LPOS    ;
  36:  R[90]=R[90]+1    ;
  37:  UFRAME_NUM=1 ;
  38:  UTOOL_NUM=1 ;
  39:J P[6] 22% FINE    ;
  40:  UFRAME_NUM=0 ;
  41:  UTOOL_NUM=9 ;
  42:  PR[R[90]]=LPOS    ;
  43:  R[90]=R[90]+1    ;
  44:  UFRAME_NUM=1 ;
  45:  UTOOL_NUM=1 ;
  46:L P[7] 200mm/sec FINE    ;
  47:  UFRAME_NUM=0 ;
  48:  UTOOL_NUM=9 ;
  49:  PR[R[90]]=LPOS    ;
  50:  R[90]=R[90]+1    ;
  51:  UFRAME_NUM=1 ;
  52:  UTOOL_NUM=1 ;
  53:L P[8] 200mm/sec FINE    ;
  54:  UFRAME_NUM=0 ;
  55:  UTOOL_NUM=9 ;
  56:  PR[R[90]]=LPOS    ;
  57:  R[90]=R[90]+1    ;
  58:  UFRAME_NUM=1 ;
  59:  UTOOL_NUM=1 ;
  60:J P[9] 22% FINE    ;
  61:  UFRAME_NUM=0 ;
  62:  UTOOL_NUM=9 ;
  63:  PR[R[90]]=LPOS    ;
  64:  R[90]=R[90]+1    ;
  65:  UFRAME_NUM=1 ;
  66:  UTOOL_NUM=1 ;
  67:J P[10] 22% FINE    ;
  68:  UFRAME_NUM=0 ;
  69:  UTOOL_NUM=9 ;
  70:  PR[R[90]]=LPOS    ;
  71:  R[90]=R[90]+1    ;
  72:  UFRAME_NUM=1 ;
  73:  UTOOL_NUM=1 ;
  74:L P[11] 200mm/sec FINE    ;
  75:  UFRAME_NUM=0 ;
  76:  UTOOL_NUM=9 ;
  77:  PR[R[90]]=LPOS    ;
  78:  R[90]=R[90]+1    ;
  79:  UFRAME_NUM=1 ;
  80:  UTOOL_NUM=1 ;
  81:J P[12] 22% FINE    ;
  82:  UFRAME_NUM=0 ;
  83:  UTOOL_NUM=9 ;
  84:  PR[R[90]]=LPOS    ;
  85:  R[90]=R[90]+1    ;
  86:  UFRAME_NUM=1 ;
  87:  UTOOL_NUM=1 ;
  88:L P[13] 200mm/sec FINE    ;
  89:  UFRAME_NUM=0 ;
  90:  UTOOL_NUM=9 ;
  91:  PR[R[90]]=LPOS    ;
  92:  R[90]=R[90]+1    ;
  93:  UFRAME_NUM=1 ;
  94:  UTOOL_NUM=1 ;
  95:J P[14] 22% FINE    ;
  96:  UFRAME_NUM=0 ;
  97:  UTOOL_NUM=9 ;
  98:  PR[R[90]]=LPOS    ;
  99:  R[90]=R[90]+1    ;
 100:  UFRAME_NUM=1 ;
 101:  UTOOL_NUM=1 ;
 102:L P[15] 200mm/sec FINE    ;
 103:  UFRAME_NUM=0 ;
 104:  UTOOL_NUM=9 ;
 105:  PR[R[90]]=LPOS    ;
 106:  R[90]=R[90]+1    ;
 107:  UFRAME_NUM=1 ;
 108:  UTOOL_NUM=1 ;
 109:J P[16] 22% FINE    ;
 110:  UFRAME_NUM=0 ;
 111:  UTOOL_NUM=9 ;
 112:  PR[R[90]]=LPOS    ;
 113:  R[90]=R[90]+1    ;
 114:  UFRAME_NUM=1 ;
 115:  UTOOL_NUM=1 ;
 116:L P[17] 200mm/sec FINE    ;
 117:  UFRAME_NUM=0 ;
 118:  UTOOL_NUM=9 ;
 119:  PR[R[90]]=LPOS    ;
 120:  R[90]=R[90]+1    ;
 121:  UFRAME_NUM=1 ;
 122:  UTOOL_NUM=1 ;
 123:J P[12] 22% FINE    ;
 124:  UFRAME_NUM=0 ;
 125:  UTOOL_NUM=9 ;
 126:  PR[R[90]]=LPOS    ;
 127:  R[90]=R[90]+1    ;
 128:  UFRAME_NUM=1 ;
 129:  UTOOL_NUM=1 ;
 130:L P[18] 200mm/sec FINE    ;
 131:  UFRAME_NUM=0 ;
 132:  UTOOL_NUM=9 ;
 133:  PR[R[90]]=LPOS    ;
 134:  R[90]=R[90]+1    ;
 135:  UFRAME_NUM=1 ;
 136:  UTOOL_NUM=1 ;
 137:J P[19] 22% FINE    ;
 138:  UFRAME_NUM=0 ;
 139:  UTOOL_NUM=9 ;
 140:  PR[R[90]]=LPOS    ;
 141:  R[90]=R[90]+1    ;
 142:  UFRAME_NUM=1 ;
 143:  UTOOL_NUM=1 ;
 144:L P[20] 200mm/sec FINE    ;
 145:  UFRAME_NUM=0 ;
 146:  UTOOL_NUM=9 ;
 147:  PR[R[90]]=LPOS    ;
 148:  R[90]=R[90]+1    ;
 149:  UFRAME_NUM=1 ;
 150:  UTOOL_NUM=1 ;
 151:J P[21] 22% FINE    ;
 152:  UFRAME_NUM=0 ;
 153:  UTOOL_NUM=9 ;
 154:  PR[R[90]]=LPOS    ;
 155:  R[90]=R[90]+1    ;
 156:  UFRAME_NUM=1 ;
 157:  UTOOL_NUM=1 ;
 158:L P[22] 200mm/sec FINE    ;
 159:  UFRAME_NUM=0 ;
 160:  UTOOL_NUM=9 ;
 161:  PR[R[90]]=LPOS    ;
 162:  R[90]=R[90]+1    ;
 163:  UFRAME_NUM=1 ;
 164:  UTOOL_NUM=1 ;
 165:J P[12] 22% FINE    ;
 166:  UFRAME_NUM=0 ;
 167:  UTOOL_NUM=9 ;
 168:  PR[R[90]]=LPOS    ;
 169:  R[90]=R[90]+1    ;
 170:  UFRAME_NUM=1 ;
 171:  UTOOL_NUM=1 ;
 172:L P[23] 200mm/sec FINE    ;
 173:  UFRAME_NUM=0 ;
 174:  UTOOL_NUM=9 ;
 175:  PR[R[90]]=LPOS    ;
 176:  R[90]=R[90]+1    ;
 177:  UFRAME_NUM=1 ;
 178:  UTOOL_NUM=1 ;
 179:J P[24] 22% FINE    ;
 180:  UFRAME_NUM=0 ;
 181:  UTOOL_NUM=9 ;
 182:  PR[R[90]]=LPOS    ;
 183:  R[90]=R[90]+1    ;
 184:  UFRAME_NUM=1 ;
 185:  UTOOL_NUM=1 ;
 186:L P[25] 200mm/sec FINE    ;
 187:  UFRAME_NUM=0 ;
 188:  UTOOL_NUM=9 ;
 189:  PR[R[90]]=LPOS    ;
 190:  R[90]=R[90]+1    ;
 191:  UFRAME_NUM=1 ;
 192:  UTOOL_NUM=1 ;
 193:J P[26] 22% FINE    ;
 194:  UFRAME_NUM=0 ;
 195:  UTOOL_NUM=9 ;
 196:  PR[R[90]]=LPOS    ;
 197:  R[90]=R[90]+1    ;
 198:  UFRAME_NUM=1 ;
 199:  UTOOL_NUM=1 ;
 200:L P[27] 200mm/sec FINE    ;
 201:  UFRAME_NUM=0 ;
 202:  UTOOL_NUM=9 ;
 203:  PR[R[90]]=LPOS    ;
 204:  R[90]=R[90]+1    ;
 205:  UFRAME_NUM=1 ;
 206:  UTOOL_NUM=1 ;
 207:L P[28] 200mm/sec FINE    ;
 208:  UFRAME_NUM=0 ;
 209:  UTOOL_NUM=9 ;
 210:  PR[R[90]]=LPOS    ;
 211:  R[90]=R[90]+1    ;
 212:  UFRAME_NUM=1 ;
 213:  UTOOL_NUM=1 ;
 214:  UFRAME_NUM=3 ;
 215:L P[29] 200mm/sec FINE    ;
 216:  UFRAME_NUM=0 ;
 217:  UTOOL_NUM=9 ;
 218:  PR[R[90]]=LPOS    ;
 219:  R[90]=R[90]+1    ;
 220:  UFRAME_NUM=3 ;
 221:  UTOOL_NUM=1 ;
 222:  UFRAME_NUM=4 ;
 223:L P[30] 200mm/sec FINE    ;
 224:  UFRAME_NUM=0 ;
 225:  UTOOL_NUM=9 ;
 226:  PR[R[90]]=LPOS    ;
 227:  R[90]=R[90]+1    ;
 228:  UFRAME_NUM=4 ;
 229:  UTOOL_NUM=1 ;
 230:L P[30] 200mm/sec FINE    ;
 231:  UFRAME_NUM=0 ;
 232:  UTOOL_NUM=9 ;
 233:  PR[R[90]]=LPOS    ;
 234:  R[90]=R[90]+1    ;
 235:  UFRAME_NUM=4 ;
 236:  UTOOL_NUM=1 ;
 237:  UFRAME_NUM=1 ;
 238:L P[31] 200mm/sec FINE    ;
 239:  UFRAME_NUM=0 ;
 240:  UTOOL_NUM=9 ;
 241:  PR[R[90]]=LPOS    ;
 242:  R[90]=R[90]+1    ;
 243:  UFRAME_NUM=1 ;
 244:  UTOOL_NUM=1 ;
/POS
P[1]{
   GP1:
	UF : 1, UT : 1,		CONFIG : 'N U T, 0, 0, 0',
	X =    75.000  mm,	Y =    20.000  mm,	Z =   282.000  mm,
	W =   180.000 deg,	P =     0.000 deg,	R =     0.000 deg
};
P[2]{
   GP1:
	UF : 1, UT : 1,		CONFIG : 'N U T, 0, 0, 0',
	X =    53.000  mm,	Y =    10.000  mm,	Z =   262.000  mm,
	W =   180.000 deg,	P =     0.000 deg,	R =   -25.000 deg
};
P[3]{
   GP1:
	UF : 1, UT : 1,		CONFIG : 'N U T, 0, 0, 0',
	X =   180.000  mm,	Y =   125.000  mm,	Z =   268.000  mm,
	W =  -174.765 deg,	P =     4.961 deg,	R =    -9.563 deg
};
P[4]{
   GP1:
	UF : 1, UT : 1,		CONFIG : 'N U T, 0, 0, 0',
	X =    90.000  mm,	Y =    20.000  mm,	Z =   282.000  mm,
	W =   180.000 deg,	P =     0.000 deg,	R =     0.000 deg
};
P[5]{
   GP1:
	UF : 1, UT : 1,		CONFIG : 'N U T, 0, 0, 0',
	X =    53.000  mm,	Y =     0.000  mm,	Z =   262.000  mm,
	W =   180.000 deg,	P =     0.000 deg,	R =   -25.000 deg
};
P[6]{
   GP1:
	UF : 1, UT : 1,		CONFIG : 'N U T, 0, 0, 0',
	X =   180.000  mm,	Y =   130.000  mm,	Z =   268.000  mm,
	W =  -174.765 deg,	P =     4.961 deg,	R =    -9.563 deg
};
P[7]{
   GP1:
	UF : 1, UT : 1,		CONFIG : 'N U T, 0, 0, 0',
	X =   105.000  mm,	Y =    20.000  mm,	Z =   282.000  mm,
	W =   180.000 deg,	P =     0.000 deg,	R =     0.000 deg
};
P[8]{
   GP1:
	UF : 1, UT : 1,		CONFIG : 'N U T, 0, 0, 0',
	X =    53.000  mm,	Y =   -10.000  mm,	Z =   262.000  mm,
	W =   180.000 deg,	P =     0.000 deg,	R =   -25.000 deg
};
P[9]{
   GP1:
	UF : 1, UT : 1,		CONFIG : 'N U T, 0, 0, 0',
	X =   180.000  mm,	Y =   135.000  mm,	Z =   268.000  mm,
	W =  -174.765 deg,	P =     4.961 deg,	R =    -9.563 deg
};
P[10]{
   GP1:
	UF : 1, UT : 1,		CONFIG : 'N U T, 0, 0, 0',
	X =   173.000  mm,	Y =   120.000  mm,	Z =   270.000  mm,
	W =   145.000 deg,	P =     0.000 deg,	R =     0.000 deg
};
P[11]{
   GP1:
	UF : 1, UT : 1,		CONFIG : 'N U T, 0, 0, 0',
	X =   173.000  mm,	Y =   115.000  mm,	Z =   270.000  mm,
	W =   145.000 deg,	P =     0.000 deg,	R =     0.000 deg
};
P[12]{
   GP1:
	UF : 1, UT : 1,		CONFIG : 'N U T, 0, 0, 0',
	X =    60.000  mm,	Y =    20.000  mm,	Z =   265.000  mm,
	W =     0.000 deg,	P =   -80.000 deg,	R =   180.000 deg
};
P[13]{
   GP1:
	UF : 1, UT : 1,		CONFIG : 'N U T, 0, 0, 0',
	X =    65.000  mm,	Y =    20.000  mm,	Z =   265.000  mm,
	W =     0.000 deg,	P =   -80.000 deg,	R =   180.000 deg
};
P[14]{
   GP1:
	UF : 1, UT : 1,		CONFIG : 'N U T, 0, 0, 0',
	X =    60.000  mm,	Y =    20.000  mm,	Z =   262.000  mm,
	W =   180.000 deg,	P =     0.000 deg,	R =   -70.000 deg
};
P[15]{
   GP1:
	UF : 1, UT : 1,		CONFIG : 'N U T, 0, 0, 0',
	X =    60.000  mm,	Y =    15.000  mm,	Z =   262.000  mm,
	W =   180.000 deg,	P =     0.000 deg,	R =   -70.000 deg
};
P[16]{
   GP1:
	UF : 1, UT : 1,		CONFIG : 'N U T, 0, 0, 0',
	X =   173.000  mm,	Y =   120.000  mm,	Z =   270.000  mm,
	W =   110.000 deg,	P =     0.000 deg,	R =     0.000 deg
};
P[17]{
   GP1:
	UF : 1, UT : 1,		CONFIG : 'N U T, 0, 0, 0',
	X =   173.000  mm,	Y =   110.000  mm,	Z =   270.000  mm,
	W =   110.000 deg,	P =     0.000 deg,	R =     0.000 deg
};
P[18]{
   GP1:
	UF : 1, UT : 1,		CONFIG : 'N U T, 0, 0, 0',
	X =    70.000  mm,	Y =    20.000  mm,	Z =   265.000  mm,
	W =     0.000 deg,	P =   -80.000 deg,	R =   180.000 deg
};
P[19]{
   GP1:
	UF : 1, UT : 1,		CONFIG : 'N U T, 0, 0, 0',
	X =    60.000  mm,	Y =    20.000  mm,	Z =   262.000  mm,
	W =   180.000 deg,	P =     0.000 deg,	R =  -140.000 deg
};
P[20]{
   GP1:
	UF : 1, UT : 1,		CONFIG : 'N U T, 0, 0, 0',
	X =    60.000  mm,	Y =    10.000  mm,	Z =   262.000  mm,
	W =   180.000 deg,	P =     0.000 deg,	R =  -140.000 deg
};
P[21]{
   GP1:
	UF : 1, UT : 1,		CONFIG : 'N U T, 0, 0, 0',
	X =   173.000  mm,	Y =   120.000  mm,	Z =   270.000  mm,
	W =    75.000 deg,	P =     0.000 deg,	R =     0.000 deg
};
P[22]{
   GP1:
	UF : 1, UT : 1,		CONFIG : 'N U T, 0, 0, 0',
	X =   173.000  mm,	Y =   105.000  mm,	Z =   270.000  mm,
	W =    75.000 deg,	P =     0.000 deg,	R =     0.000 deg
};
P[23]{
   GP1:
	UF : 1, UT : 1,		CONFIG : 'N U T, 0, 0, 0',
	X =    75.000  mm,	Y =    20.000  mm,	Z =   265.000  mm,
	W =     0.000 deg,	P =   -80.000 deg,	R =   180.000 deg
};
P[24]{
   GP1:
	UF : 1, UT : 1,		CONFIG : 'N U T, 0, 0, 0',
	X =    60.000  mm,	Y =    20.000  mm,	Z =   262.000  mm,
	W =   180.000 deg,	P =     0.000 deg,	R =   150.000 deg
};
P[25]{
   GP1:
	UF : 1, UT : 1,		CONFIG : 'N U T, 0, 0, 0',
	X =    60.000  mm,	Y =     5.000  mm,	Z =   262.000  mm,
	W =   180.000 deg,	P =     0.000 deg,	R =   150.000 deg
};
P[26]{
   GP1:
	UF : 1, UT : 1,		CONFIG : 'N U T, 0, 0, 0',
	X =   180.000  mm,	Y =   120.000  mm,	Z =   260.000  mm,
	W =   180.000 deg,	P =     0.000 deg,	R =   100.000 deg
};
P[27]{
   GP1:
	UF : 1, UT : 1,		CONFIG : 'N U T, 0, 0, 0',
	X =   180.000  mm,	Y =   125.000  mm,	Z =   260.000  mm,
	W =   180.000 deg,	P =     0.000 deg,	R =   100.000 deg
};
P[28]{
   GP1:
	UF : 1, UT : 1,		CONFIG : 'N U T, 0, 0, 0',
	X =   128.000  mm,	Y =    40.000  mm,	Z =   250.000  mm,
	W =   180.000 deg,	P =     0.000 deg,	R =     0.000 deg
};
P[29]{
   GP1:
	UF : 3, UT : 1,		CONFIG : 'N U T, 0, 0, 0',
	X =   120.000  mm,	Y =    40.000  mm,	Z =   240.000  mm,
	W =   180.000 deg,	P =     0.000 deg,	R =     0.000 deg
};
P[30]{
   GP1:
	UF : 4, UT : 1,		CONFIG : 'N U T, 0, 0, 0',
	X =   120.000  mm,	Y =    40.000  mm,	Z =   240.000  mm,
	W =   180.000 deg,	P =     0.000 deg,	R =     0.000 deg
};
P[31]{
   GP1:
	UF : 1, UT : 1,		CONFIG : 'N U T, 0, 0, 0',
	X =    60.000  mm,	Y =    20.000  mm,	Z =   255.000  mm,
	W =   180.000 deg,	P =     0.000 deg,	R =     0.000 deg
};
/END
