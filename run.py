from glob import glob
import os



class GCODE(object):
    def __init__(self, G:int|str, X:int|float|str=None, Y:int|float|str=None, F:int|float|str=180, U:int|float|str=None, V:int|float|str=None, y_offset=0., x_offset=0.):
        self.G = int(G)
        self.X = float(X) if X is not None else None
        self.Y = float(Y) if Y is not None else None

        self.U = float(U) if U is not None else self.X
        self.V = float(V) if V is not None else self.Y

        self.F = float(F)
        self.x_offset = float(x_offset)
        self.y_offset = float(y_offset)

    def __str__(self):
        ret_str = f"G{self.G} "
        if self.X is not None:
            ret_str += f"X{round(self.X + self.x_offset, 4):.4f} "
        if self.Y is not None:
            ret_str += f"Y{round(self.Y + self.y_offset, 4):.4f} "
        if self.U is not None:
            ret_str += f"U{round(self.U + self.y_offset, 4):.4f} "
        if self.V is not None:
            ret_str += f"V{round(self.V + self.y_offset, 4):.4f} "
        if self.G == 1:
            ret_str += f"F{round(self.F,4):.4f}"
        return ret_str

class GCODE_from_line(GCODE):
    def __init__(self, code:str, **kwargs):
        self.code = code.strip().split(" ")
        for element in self.code:
            if element[0] not in kwargs:
                kwargs[element[0]] = element[1:]
        super().__init__(**kwargs)



class NC_code(object):
    def __init__(self, filename, block_height = 40, free_space = 40, vertical_offset = 5):
        with open(filename, 'r') as f:
            content = [l.strip() for l in f.readlines()]
        ii = 0
        self.og_content = content
        while "Cutting Blocks" not in content[ii]:
            ii += 1
        ii_preface = ii
        self.G_block_cut_close = GCODE_from_line(content[ii+4])

        while "Start cutting Upper Wing Surface" not in content[ii]:
            ii += 1
        ii_end_of_block = ii-1
        self.G_block_cut_far = GCODE_from_line(content[ii-5])
        # self.X_TE = GCODE_from_line(content[ii+1]).X
        while "G4 P" not in content[ii]:
            ii += 1
        while "End cutting Upper Wing Surface" not in content[ii]:
            ii+=1
        ii_last_line_upper = ii-3
        ii_first_line_lower = ii + 4
        while "End cutting Lower Wing Surface" not in content[ii]:
            ii+=1
        ii_final_coordinate = ii -2
        self.G_final = GCODE_from_line(content[ii_final_coordinate])
        self.G_final.X = self.G_block_cut_far.X + 5
        self.G_final.U = self.G_block_cut_far.U + 5
        self.G_end_upper = GCODE_from_line(content[ii_last_line_upper])
        self.G_start_lower = GCODE_from_line(content[ii_first_line_lower])
        self.G_cut_out_upper = GCODE_from_line(str(self.G_end_upper))
        self.G_cut_out_lower = GCODE_from_line(str(self.G_start_lower))
        if abs(self.G_end_upper.X - self.G_block_cut_close.X) < abs(self.G_end_upper.X - self.G_block_cut_far.X):
            relevant_end = self.G_block_cut_close
        else:
            relevant_end = self.G_block_cut_far

        self.G_cut_out_upper.X = relevant_end.X
        self.G_cut_out_upper.U = relevant_end.U
        self.G_cut_out_lower.X = relevant_end.X
        self.G_cut_out_lower.U = relevant_end.U
        self.G_cut_out_upper.F = 180
        self.G_cut_out_lower.F = 180
        self.G_start_lower.F = 180
        self.G_cut_out_upper.y_offset = vertical_offset/2
        self.G_cut_out_lower.y_offset = -vertical_offset/2
        self.G_start_lower.y_offset = -vertical_offset/2
        self.modified_content = content[:ii_preface+1]
        self.modified_content.extend([
            "G94",
            str(GCODE(G=0,X = -5,Y=block_height+free_space,)),
            str(GCODE(G=0,Y=block_height+5,)),
            "G4 P200",
            str(GCODE(G=0, X = self.G_block_cut_close.X, U=self.G_block_cut_close.U,)),
            str(GCODE(G=1, Y=0)),
            "G4 P200",
            str(GCODE(G=1, X = self.G_block_cut_close.X-2, U=self.G_block_cut_close.U-2,)),
            "G4 P1000",
            str(GCODE(G=0,Y=block_height+free_space,)),
            str(GCODE(G=0, X = self.G_block_cut_far.X, U=self.G_block_cut_far.U,)),
            "G4 P200",
            str(GCODE(G=0,Y=block_height+5,)),
            str(GCODE(G=1, Y=0)),
            "G4 P200",
            str(GCODE(G=1, X = self.G_block_cut_far.X+2, U=self.G_block_cut_far.U+2,)),
            "G4 P1000",
            str(GCODE(G=0, Y=block_height + free_space, )),
            "M0",
            str(GCODE_from_line(content[ii_end_of_block+3],G=0, x_offset=5, y_offset=vertical_offset/2)),
            "G93",
        ])
        for ii in range(ii_end_of_block+3, ii_last_line_upper+2):
            if "G1" in content[ii]:
                self.modified_content.append(str(GCODE_from_line(content[ii], y_offset=vertical_offset/2)))
            else:
                self.modified_content.append(content[ii])
        self.modified_content.extend([
            "G94",
            str(self.G_cut_out_upper),
            str(self.G_cut_out_lower),
            str(self.G_start_lower),
            "G93",
            "G4 P200"
        ])
        for ii in range(ii_first_line_lower, ii_final_coordinate-3): # len(content)):
            # if "M0" in content[ii]:
            #     continue
            if "G1" in content[ii]:
                self.modified_content.append(str(GCODE_from_line(content[ii], y_offset=-vertical_offset/2)))
            else:
                self.modified_content.append(content[ii])
        self.modified_content.extend([
            str(GCODE_from_line(content[ii_final_coordinate-3], x_offset=5, y_offset=-vertical_offset/2)),
            str(GCODE_from_line(content[ii_final_coordinate-3],G=1, x_offset=10, y_offset=-vertical_offset/2)),
            "G4 P500",
            str(GCODE(G=0,Y=block_height+free_space,)),

        ])
        self.modified_content.extend(content[ii_final_coordinate+2:])
        with open(os.path.join('modified', filename), 'w') as f:
            f.write('\n'.join(self.modified_content))
        pass


if __name__ == "__main__":
    for folder in 'parsed', 'modified':
        os.makedirs(os.path.join('.', folder), exist_ok=True)
    for filename in glob('*.nc'):
        nc_code = NC_code(filename)
        print(filename)