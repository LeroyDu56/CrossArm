/PROG  TWPOS
/ATTR
OWNER		= MNEDITOR;
COMMENT		= "TwPos";
PROG_SIZE	= 0;
CREATE		= DATE 26-01-01  TIME 00:00:00;
MODIFIED	= DATE 26-01-01  TIME 00:00:00;
FILE_NAME	= ;
VERSION		= 0;
LINE_COUNT	= 5;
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
   1:  !RAPID TpWriteProbe.TwPos ;
   2:  R[3:Calc1]=PR[99,1]    ;
   3:  R[4:Calc2]=PR[99,2]    ;
   4:  R[5:Calc3]=PR[99,3]    ;
   5:  CALL CA_TPWRITE(1,10,'At [',R[3],',',R[4],',',R[5],']') ;
/POS
/END
