import { useEditor, EditorContent } from "@tiptap/react";
import StarterKit from "@tiptap/starter-kit";
import Link from "@tiptap/extension-link";
import { Bold, Italic, List, ListOrdered, Heading2, Heading3, Quote, Undo, Redo, Link as LinkIcon, Minus } from "lucide-react";
import { useEffect } from "react";

const ToolbarBtn = ({ onClick, active, children, testid }) => (
  <button
    type="button"
    onClick={onClick}
    data-testid={testid}
    className={`p-2 rounded-md text-sm transition ${active ? "bg-emerald-600 text-white" : "text-slate-600 hover:bg-emerald-50 hover:text-emerald-700"}`}
  >
    {children}
  </button>
);

export default function RichTextEditor({ value, onChange, placeholder = "Tulis konten berita..." }) {
  const editor = useEditor({
    extensions: [
      StarterKit.configure({ heading: { levels: [2, 3] } }),
      Link.configure({ openOnClick: false, HTMLAttributes: { class: "text-emerald-700 underline" } }),
    ],
    content: value || "",
    editorProps: {
      attributes: {
        class: "prose prose-slate max-w-none min-h-[220px] p-4 focus:outline-none prose-headings:font-display prose-a:text-emerald-700 prose-strong:text-slate-900",
        "data-testid": "rte-editor",
      },
    },
    onUpdate: ({ editor }) => onChange(editor.getHTML()),
  });

  useEffect(() => {
    if (editor && value !== undefined && editor.getHTML() !== value && value === "") {
      editor.commands.setContent("");
    }
    // eslint-disable-next-line
  }, [value === ""]);

  if (!editor) return null;

  const setLink = () => {
    const prev = editor.getAttributes("link").href;
    const url = window.prompt("URL", prev || "https://");
    if (url === null) return;
    if (url === "") { editor.chain().focus().extendMarkRange("link").unsetLink().run(); return; }
    editor.chain().focus().extendMarkRange("link").setLink({ href: url }).run();
  };

  return (
    <div className="border border-slate-200 rounded-xl overflow-hidden bg-white" data-testid="rich-text-editor">
      <div className="flex flex-wrap gap-1 border-b border-slate-200 p-2 bg-slate-50">
        <ToolbarBtn testid="rte-bold" onClick={() => editor.chain().focus().toggleBold().run()} active={editor.isActive("bold")}><Bold className="w-4 h-4"/></ToolbarBtn>
        <ToolbarBtn testid="rte-italic" onClick={() => editor.chain().focus().toggleItalic().run()} active={editor.isActive("italic")}><Italic className="w-4 h-4"/></ToolbarBtn>
        <div className="w-px bg-slate-200 mx-1"/>
        <ToolbarBtn testid="rte-h2" onClick={() => editor.chain().focus().toggleHeading({ level: 2 }).run()} active={editor.isActive("heading", { level: 2 })}><Heading2 className="w-4 h-4"/></ToolbarBtn>
        <ToolbarBtn testid="rte-h3" onClick={() => editor.chain().focus().toggleHeading({ level: 3 }).run()} active={editor.isActive("heading", { level: 3 })}><Heading3 className="w-4 h-4"/></ToolbarBtn>
        <div className="w-px bg-slate-200 mx-1"/>
        <ToolbarBtn testid="rte-ul" onClick={() => editor.chain().focus().toggleBulletList().run()} active={editor.isActive("bulletList")}><List className="w-4 h-4"/></ToolbarBtn>
        <ToolbarBtn testid="rte-ol" onClick={() => editor.chain().focus().toggleOrderedList().run()} active={editor.isActive("orderedList")}><ListOrdered className="w-4 h-4"/></ToolbarBtn>
        <ToolbarBtn testid="rte-quote" onClick={() => editor.chain().focus().toggleBlockquote().run()} active={editor.isActive("blockquote")}><Quote className="w-4 h-4"/></ToolbarBtn>
        <ToolbarBtn testid="rte-hr" onClick={() => editor.chain().focus().setHorizontalRule().run()}><Minus className="w-4 h-4"/></ToolbarBtn>
        <ToolbarBtn testid="rte-link" onClick={setLink} active={editor.isActive("link")}><LinkIcon className="w-4 h-4"/></ToolbarBtn>
        <div className="w-px bg-slate-200 mx-1"/>
        <ToolbarBtn testid="rte-undo" onClick={() => editor.chain().focus().undo().run()}><Undo className="w-4 h-4"/></ToolbarBtn>
        <ToolbarBtn testid="rte-redo" onClick={() => editor.chain().focus().redo().run()}><Redo className="w-4 h-4"/></ToolbarBtn>
      </div>
      <EditorContent editor={editor} placeholder={placeholder} />
    </div>
  );
}
