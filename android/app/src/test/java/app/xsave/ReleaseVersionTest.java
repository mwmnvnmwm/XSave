package app.xsave;
import org.junit.Test;
import static org.junit.Assert.*;
public class ReleaseVersionTest {
    @Test public void comparesNumericVersionParts(){assertTrue(ReleaseVersion.compare("1.10.0","1.9.9")>0);assertTrue(ReleaseVersion.compare("2.0.0","1.99.99")>0);assertEquals(0,ReleaseVersion.compare("1.7.0","1.7.0"));}
    @Test public void rejectsIncompleteAndPreviewVersions(){for(String value:new String[]{"1.2","v1.7.0","1.7.0-beta","../1.7.0"})try{ReleaseVersion.compare(value,"1.0.0");fail(value);}catch(IllegalArgumentException expected){}}
}
