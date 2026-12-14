package app.xsave;

import android.content.Context;
import java.io.*;
import java.nio.file.*;
import java.util.Comparator;

final class TaskFiles {
    static void remove(Context context,String id) throws IOException {
        if(!id.matches("[A-Za-z0-9-]+"))throw new IOException("Invalid task ID");
        File external=context.getExternalFilesDir("staging");
        if(external!=null)clear(new File(external,id),external);
        File internal=new File(context.getFilesDir(),"staging");clear(new File(internal,id),internal);
        Covers.remove(context,id);
    }
    private static void clear(File folder,File base) throws IOException {
        if(!folder.getCanonicalFile().getParentFile().equals(base.getCanonicalFile()))throw new IOException("Invalid staging path");
        if(!folder.exists())return;
        // walk does not follow symbolic links.
        try(java.util.stream.Stream<Path> paths=Files.walk(folder.toPath())){
            Path[] entries=paths.sorted(Comparator.reverseOrder()).toArray(Path[]::new);
            for(Path path:entries)Files.deleteIfExists(path);
        }
    }
}
