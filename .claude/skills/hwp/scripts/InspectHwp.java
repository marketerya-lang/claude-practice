import java.util.List;

import kr.dogfoot.hwplib.object.HWPFile;
import kr.dogfoot.hwplib.object.bodytext.Section;
import kr.dogfoot.hwplib.object.bodytext.control.Control;
import kr.dogfoot.hwplib.object.bodytext.control.ControlType;
import kr.dogfoot.hwplib.object.bodytext.paragraph.Paragraph;
import kr.dogfoot.hwplib.object.bodytext.paragraph.lineseg.LineSegItem;
import kr.dogfoot.hwplib.reader.HWPReader;
import kr.dogfoot.hwplib.tool.textextractor.TextExtractMethod;
import kr.dogfoot.hwplib.tool.textextractor.TextExtractor;

/**
 * HWP 파일을 다시 읽어 구조·본문 글자·쪽 나눔을 출력한다. (만든 파일이 제대로 읽히는지 확인용)
 *
 * 사용법: java -cp hwplib-1.1.11.jar InspectHwp.java [--lines] [--no-text] file.hwp
 *   --lines    문단별 줄 배치(LINE_SEG)도 출력
 *   --no-text  본문 글자 출력 생략
 */
public class InspectHwp {
    public static void main(String[] args) throws Exception {
        boolean lines = false, text = true;
        String path = null;
        for (String a : args) {
            if (a.equals("--lines")) lines = true;
            else if (a.equals("--no-text")) text = false;
            else path = a;
        }
        if (path == null) {
            System.err.println("사용법: java -cp hwplib-1.1.11.jar InspectHwp.java [--lines] [--no-text] file.hwp");
            System.exit(2);
        }
        HWPFile f = HWPReader.fromFile(path);
        System.out.println("버전 " + f.getFileHeader().getVersion() + ", 압축 " + f.getFileHeader().isCompressed());
        System.out.println("글자 모양 " + f.getDocInfo().getCharShapeList().size()
                + " / 문단 모양 " + f.getDocInfo().getParaShapeList().size()
                + " / 테두리·배경 " + f.getDocInfo().getBorderFillList().size()
                + " / 그림 데이터 " + f.getBinData().getEmbeddedBinaryDataList().size());

        int tables = 0, gso = 0, pages = 0;
        for (Section s : f.getBodyText().getSectionList()) {
            for (int i = 0; i < s.getParagraphCount(); i++) {
                Paragraph p = s.getParagraph(i);
                if (p.getControlList() != null) {
                    for (Control c : p.getControlList()) {
                        if (c.getType() == ControlType.Table) tables++;
                        if (c.getType() == ControlType.Gso) gso++;
                    }
                }
                List<LineSegItem> segs = p.getLineSeg() == null ? List.of() : p.getLineSeg().getLineSegItemList();
                for (LineSegItem it : segs) if ((it.getTag().getValue() & 1) != 0) pages++;
                if (lines) {
                    String t = p.getNormalString().replace("\n", " ");
                    if (t.length() > 24) t = t.substring(0, 24) + "…";
                    StringBuilder sb = new StringBuilder();
                    for (LineSegItem it : segs) {
                        sb.append(String.format(" [시작=%d y=%d 높이=%d 간격=%d x=%d 폭=%d%s]",
                                it.getTextStartPosition(), it.getLineVerticalPosition(), it.getLineHeight(),
                                it.getLineSpace(), it.getStartPositionFromColumn(), it.getSegmentWidth(),
                                (it.getTag().getValue() & 1) != 0 ? " 새쪽" : ""));
                    }
                    System.out.printf("%3d 문단모양=%d 글자수=%d '%s'%s%n", i, p.getHeader().getParaShapeId(),
                            p.getHeader().getCharacterCount(), t, sb);
                }
            }
        }
        System.out.println("문단 " + f.getBodyText().getSectionList().get(0).getParagraphCount()
                + " / 표 " + tables + " / 그림·도형 " + gso + " / 저장된 쪽 나눔 기준 예상 쪽수 " + Math.max(pages, 1));
        if (text) {
            System.out.println("---- 본문 ----");
            System.out.println(TextExtractor.extract(f, TextExtractMethod.InsertControlTextBetweenParagraphText));
        }
    }
}
